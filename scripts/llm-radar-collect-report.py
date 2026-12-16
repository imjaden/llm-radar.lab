#!/usr/bin/env python3
"""llm-radar 采集报告 → 飞书（no_agent cron 脚本，零 LLM）。

两种模式（stdout 即消息正文；正常态静默靠「无输出」实现）:
  --digest  每日采集日报（固定输出，每天 1 条）
  --alert   异常告警（watchdog：无异常 → 空 stdout；异常指纹变化才发；恢复补一条）

落点: 本文件为唯一实现（在本仓 git 内，2026-12-12 由 ops profile 迁入）；
      `~/.hermes/profiles/ops/scripts/llm-radar-report-watch.py` 只留薄壳 exec 本文件。
模板定稿: documents/ops/collect-report-notify-v1.0-<date>.md（用户样张逐字实现）
  · 日期只出现在产物时间行（MM-DD）；分隔用 `・`；中英文/数字之间补空格
  · `**…**` 为字面星号（飞书纯文本不渲染 markdown，用户已知并接受）
  · 异常消息为「根因优先」：根因 → 数据陈旧 → 连败 → 修复指令
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(os.environ.get('LLM_RADAR_REPO') or Path(__file__).resolve().parents[1])
PROFILE_SCRIPTS = Path.home() / '.hermes' / 'profiles' / 'ops' / 'scripts'
JOBS_JSON = Path.home() / '.hermes' / 'profiles' / 'ops' / 'cron' / 'jobs.json'
STATE = REPO / 'cache' / 'records' / 'collect-report-state.json'
DEFERRED = REPO / 'cache' / 'records' / 'collect-report-deferred.jsonl'
NET_CACHE = REPO / 'cache' / 'records' / 'collect-report-netprobe.json'
RECOVERIES = REPO / 'cache' / 'records' / 'collect-report-recoveries.json'
RECOVERY_TTL_HOURS = 24
sys.path.insert(0, str(Path(__file__).resolve().parent))
try:                                                            # 配置真源（2026-12-16）
    import lr_config as _cfg                                    # noqa: PLC0415
except Exception:                                               # noqa: BLE001
    _cfg = None


def _cfg_get(key, default):
    try:
        return _cfg.get(key, default) if _cfg else default
    except Exception:                                           # noqa: BLE001
        return default


RUN_IDLE_HOURS = float(_cfg_get('collect.idle_hours', 7.0))     # 醒着时超过这么久没新一轮 ⇒ 未运行
WAKE_GRACE_HOURS = 2.0        # 长睡刚醒：空档属睡眠丢槽，不属采集器停摆（2026-12-13）
DEFERRED_MAX_LINES = 1000     # deferred 记账上限（行）
DEFERRED_KEEP_DAYS = 30       # deferred 记账保留窗（天）
NET_TTL_MIN = 10               # GitHub 探测结果缓存（避免每小时重复外呼）        # 恢复记录只在日报里说一次（CL363 STOP-3）
LOG = REPO / 'cache' / 'logs' / 'llm-radar-collector' / 'collector.log'

FRESH_HOURS = float(_cfg_get('alert.age_warn_hours', 36.0))   # 真源 config/llm-radar.yaml（2026-12-16: 6.5→36）
FAIL_ALERT = 3             # 全局连续失败阈值
DEGRADED_ALERT = 2         # 已降级源数量阈值
HOTSPOT_LIMIT = 6
CJK = r'\u4e00-\u9fff'

JOB_DIGEST = 'llm-radar-daily-digest'
JOB_WATCH = 'llm-radar-collect-watch'


# ---------- 通用 ----------
def norm_spacing(s: str) -> str:
    """CJK 与 ASCII 字母/数字之间补一个空格（用户样张口径: "560B大模型" → "560B 大模型"）。"""
    s = re.sub(f'([{CJK}])([A-Za-z0-9])', r'\1 \2', s or '')
    s = re.sub(f'([A-Za-z0-9])([{CJK}])', r'\1 \2', s)
    return re.sub(r' {2,}', ' ', s).strip()


def job_id(name: str) -> str:
    try:
        jobs = json.loads(JOBS_JSON.read_text())
        items = jobs if isinstance(jobs, list) else jobs.get('jobs', [])
        for j in items:
            if j.get('name') == name:
                return j.get('job_id') or j.get('id') or '?'
    except Exception:  # noqa: BLE001
        pass
    return '未创建'


def load_json(p: Path):
    return json.loads(p.read_text())


def mmdd(s: str) -> str:
    return (s or '')[:10][5:] if s and len(s) >= 10 else (s or '?')


def hhmm_local(s: str) -> str:
    """UTC ISO(Z) → 本地 HH:MM。"""
    try:
        dt = datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        return dt.astimezone().strftime('%H:%M')
    except Exception:  # noqa: BLE001
        return '?'


def tail_lines(n: int = 400) -> list:
    try:
        with LOG.open('rb') as f:
            f.seek(0, 2)
            size = f.tell()
            f.seek(max(0, size - 400_000))
            return f.read().decode('utf-8', 'replace').splitlines()[-n:]
    except Exception:  # noqa: BLE001
        return []


# ---------- 数据快照 ----------
def snapshot_facts():
    snap = load_json(REPO / 'data' / 'snapshot.json')
    stats = snap.get('stats') or {}
    gen = snap.get('generated_at') or ''
    age = None
    try:
        # O-8: `...Z` 在 py<3.11 的 fromisoformat 会抛 ⇒ 先归一（fail-open 的成因）
        dt = datetime.fromisoformat(gen.replace('Z', '+00:00') if gen.endswith('Z') else gen)
        if dt.tzinfo is not None:
            dt = dt.astimezone().replace(tzinfo=None)
        age = (datetime.now() - dt).total_seconds() / 3600
    except Exception:  # noqa: BLE001
        pass

    seen, hot = set(), []
    for h in sorted(snap.get('hotspots') or [], key=lambda x: ((x.get('date') or ''), (x.get('updated_at') or '')), reverse=True):
        key = (h.get('title') or '').strip()
        if not key or key in seen:
            continue
        seen.add(key)
        hot.append(h)
        if len(hot) >= HOTSPOT_LIMIT:
            break

    today = datetime.now().strftime('%Y-%m-%d')
    def today_count(dim, field):
        return sum(1 for e in (snap.get(dim) or []) if str(e.get(field) or '')[:10] == today)

    twitter = {}
    try:
        t = load_json(REPO / 'data' / 'twitter.json')
        twitter = {'accounts': len(t.get('targets') or []),
                   'tweets': sum(len(x.get('tweets') or []) for x in (t.get('targets') or [])),
                   'hhmm': hhmm_local(t.get('generated_at') or '')}
    except Exception:  # noqa: BLE001
        twitter = {'accounts': 0, 'tweets': 0, 'hhmm': '?'}

    return {
        'gen': gen, 'age': age, 'stats': stats, 'hotspots': hot, 'twitter': twitter,
        'dyn': {
            'llms': today_count('llms', 'last_event_date'),
            'providers': today_count('providers', 'last_event_date'),
            'people': today_count('people', 'recent_activity_date'),
            'tools': today_count('tools', 'last_update_date'),
        },
    }


# ---------- 健康事实 ----------
def scraper_keys():
    """活跃抓取源列表（从采集器源码 SCRAPERS 块取，避免硬编码/漏 techcrunch·help 这类历史残留键）。"""
    try:
        src = (REPO / 'llm-radar-collector.py').read_text(encoding='utf-8')
        i = src.index('SCRAPERS')
        return re.findall(r"^\s{4}'([a-z0-9\-]+)':\s*\{", src[i:i + 6000], re.M)
    except Exception:  # noqa: BLE001
        return []


CHROMEDRIVER_MANAGER = Path.home() / '.local' / 'bin' / 'chromedriver-manager'


def driver_facts():
    """driver 健康: 权威源 = `chromedriver-manager check --json`（与 daily-checker 同源）。

    → (msg | None, sig)
    回退（manager 不可用）: 只在**最近 24h** 的日志行里取**最新**一条 —— 原实现正序扫 tail 1200 行、
    命中第一条即 break, 报的是窗口内最老的 9 天前行（「154/155」假根因, 2026-10-26 修）。
    """
    if CHROMEDRIVER_MANAGER.exists():
        try:
            p = subprocess.run([str(CHROMEDRIVER_MANAGER), 'check', '--json'],
                               capture_output=True, text=True, timeout=90)
            st = None
            for line in reversed((p.stdout or '').splitlines()):
                line = line.strip()
                if line.startswith('{') and line.endswith('}'):
                    st = json.loads(line)
                    break
            if st:
                chrome = st.get('chrome_version') or '?'
                paths = st.get('paths') or []
                bad = sorted({str(x.get('version')) for x in paths
                              if x.get('exists') and not x.get('compatible')})
                good = sorted({str(x.get('version')) for x in paths
                               if x.get('exists') and x.get('compatible')})
                if st.get('verdict') == 'compatible' and good:
                    return None, f'ok:{chrome}:{",".join(good)}'
                if bad:
                    return (f'chromedriver {"・".join(bad)} 与本机 Chrome {chrome} 不匹配'
                            '（chromedriver-manager 判定）'), f'bad:{chrome}:{",".join(bad)}'
                return (f'chromedriver 缺失（本机 Chrome {chrome}，chromedriver-manager 判定 '
                        f'{st.get("verdict")}）'), f'missing:{chrome}'
        except Exception:  # noqa: BLE001  manager 异常时回退日志
            pass

    for line in reversed(tail_lines(1200)):
        mt = re.search(r'chromedriver 主版本 (\d+) 与本机 Chrome (\d+) 不匹配', line)
        if not mt:
            continue
        try:
            ts = datetime.strptime(line[:16], '%Y-%m-%d %H:%M')
        except ValueError:
            return None, 'log:unparsable'
        if (datetime.now() - ts).total_seconds() > 24 * 3600:
            return None, f'log:stale({ts:%m-%d %H:%M})'
        return (f'chromedriver {mt.group(1)} 与本机 Chrome {mt.group(2)} 不匹配'
                f'（最近一次 {ts:%m-%d %H:%M}）'), f'log:{mt.group(1)}:{mt.group(2)}'
    return None, 'log:none'


def health_facts():
    m = load_json(REPO / 'data' / 'metrics.json')
    sh = m.get('source_health') or {}
    degraded = sorted(k for k, v in sh.items()
                      if v.get('last_result') == 'fail' and (v.get('consecutive_fails') or 0) >= 3)

    # 源成功率: 优先 run_history 末条（手动跑不进 collector.log, 只有 metrics 全量记录）
    total = len(scraper_keys()) or None
    rh = m.get('run_history') or []
    ok = None
    if total:
        rate = (rh[-1].get('source_rate') if rh else None)
        if isinstance(rate, (int, float)):
            ok = int(round(rate * total))

    if ok is None:  # 回退: 解析日志最后一条「抓取完成，X/Y 个源成功」
        for line in reversed(tail_lines(1200)):
            mt = re.search(r'抓取完成，(\d+)/(\d+) 个源成功', line)
            if mt:
                ok, total = int(mt.group(1)), int(mt.group(2))
                break

    driver_mismatch, driver_sig = driver_facts()

    fails = [r for r in rh if not r.get('success')]
    first_fail = (fails[0].get('time') or '')[:16] if fails else ''
    last = rh[-1] if rh else {}

    return {
        'last_run_at': last.get('time') or '',
        'last_run_success': last.get('success') if last else None,
        'last_error_kind': last.get('error_kind') or '',
        'consecutive_fails': m.get('consecutive_fails') or 0,
        'degraded': degraded,
        'sources_ok': ok, 'sources_total': total,
        'driver_mismatch': driver_mismatch,
        'driver_sig': driver_sig,
        'first_fail': first_fail,
    }


def source_line(h):
    if h['sources_ok'] is None:
        return '不可读（日志缺 抓取完成 行）'
    ok, total = h['sources_ok'], h['sources_total']
    if ok == total:
        return f'本机 {ok}/{total} 成功'
    return f'本机 {ok}/{total}（{len(h["degraded"])} 源已降级）' if h['degraded'] else f'本机 {ok}/{total}（部分失败）'


# ---------- 两种消息 ----------
def proxy_state() -> str:
    """代理三态（SEC-2 / LR-SEC-024 的可见性缓解）。

    「FlClash 在运行但 7890 不可达」是 Gatekeeper 摩擦（quarantine + adhoc 签名，升级/重装后首次拉起
    需人工点「仍要打开」）的唯一可观测信号 —— cron 侧静默、面板只看数据陈旧，没有这一行就查不出来。
    """
    try:
        sys.path.insert(0, str(REPO / 'scripts'))
        from flclash_proxy import is_port_listening, is_running      # noqa: PLC0415
    except Exception as e:  # noqa: BLE001
        return f'未知（helper 不可用: {type(e).__name__}）'
    try:
        if not is_running():
            return '未运行（按需启动）'
        if is_port_listening():
            return '运行中・7890 可用'
        return '在运行但 7890 不可达（疑似待确认 Gatekeeper 授权）'
    except Exception as e:  # noqa: BLE001
        return f'未知（{type(e).__name__}）'


# ---------- 证据型根因（禁止编造） ----------
FAIL_WORDS = ('error', 'fail', '异常', '失败', '❌', 'timeout', 'timed out', 'traceback', 'rc=1', 'rc=2')


def run_gap_hours(h, now=None):
    """末轮采集距今小时数；无记录给 None（不猜）。"""
    try:
        t = datetime.fromisoformat(h.get('last_run_at') or '')
    except (TypeError, ValueError):
        return None
    return max(0.0, ((now or datetime.now()) - t).total_seconds() / 3600)


def sleep_hours_since(h, now=None):
    """末轮采集之后机器睡了多久（小时）；读不到 pmset 给 0.0（不抵扣）。"""
    try:
        start = datetime.fromisoformat(h.get('last_run_at') or '')
    except (TypeError, ValueError):
        return 0.0
    try:
        sys.path.insert(0, str(REPO / 'scripts'))
        from sleep_gate import asleep_hours_between                        # noqa: PLC0415
        return max(0.0, float(asleep_hours_between(start, now=now)))
    except Exception:                                                      # noqa: BLE001
        return 0.0


def awake_gap_hours(h, now=None):
    """墙钟 gap 扣掉睡眠时长 ⇒ 「醒着时没在采集」的真实时长（2026-12-16 口径）。"""
    gap = run_gap_hours(h, now)
    if gap is None:
        return None
    return max(0.0, gap - sleep_hours_since(h, now))


def _short_ts(s):
    """'2026-12-09T21:43:06.18' → '12-09 21:43'。"""
    try:
        return datetime.fromisoformat(s or '').strftime('%m-%d %H:%M')
    except (TypeError, ValueError):
        return '?'


def log_failure_evidence(now=None):
    """日志里 24h 内最近一条真含失败字样的行；没有 ⇒ None（此前正是一直假设有）。"""
    now = now or datetime.now()
    for line in reversed(tail_lines(400)):
        low = line.lower()
        if not any(w in low for w in FAIL_WORDS):
            continue
        try:
            ts = datetime.strptime(line[:16], '%Y-%m-%d %H:%M')
        except ValueError:
            continue
        if ts > now:
            continue
        return line.strip() if now - ts <= timedelta(hours=24) else None
    return None


def github_state(now=None, refresh=False, timeout=3):
    """GitHub 可达性（HEAD github.com/trending，实为信源之一）；结果缓存 NET_TTL_MIN。"""
    now = now or datetime.now()
    if not refresh:
        try:
            c = json.loads(NET_CACHE.read_text(encoding='utf-8'))
            if (now - datetime.fromisoformat(c['at'])).total_seconds() <= NET_TTL_MIN * 60:
                return c['data']
        except Exception:                                     # noqa: BLE001
            pass
    url = 'https://github.com/trending?since=weekly'
    data = {'ok': None, 'http': None, 'ms': None, 'error': '', 'url': url}
    t0 = time.time()
    try:
        req = urllib.request.Request(url, method='HEAD', headers={'User-Agent': 'llm-radar-watch/1.0'})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data.update(ok=True, http=r.status)
    except urllib.error.HTTPError as e:                      # 4xx/5xx 也是「能连上」
        data.update(ok=e.code < 500, http=e.code, error='' if e.code < 500 else f'HTTP {e.code}')
    except Exception as e:                                   # noqa: BLE001  超时/DNS/代理
        data.update(ok=False, error=type(e).__name__)
    data['ms'] = int((time.time() - t0) * 1000)
    try:
        NET_CACHE.parent.mkdir(parents=True, exist_ok=True)
        NET_CACHE.write_text(json.dumps({'at': now.isoformat(timespec='seconds'), 'data': data},
                                        ensure_ascii=False), encoding='utf-8')
    except OSError:
        pass
    return data


def deps_line(now=None):
    """外部依赖一行：FlClash 三态 + GitHub 可达性（回答「是代理还是网络」）。"""
    g = github_state(now)
    if g['ok'] is True:
        gh = f"可达 {g['http']}（{g['ms']}ms）"
    elif g['ok'] is False:
        gh = f"不可达（{g['error'] or '超时'}）"
    else:
        gh = f"未知（{g['error'] or '-'}）"
    return f"- 外部依赖：FlClash {proxy_state()}・GitHub {gh}"


def trigger_line(f, h, reasons, now=None):
    """把 reasons 翻成业务句子（人读第一句就说清为什么发）。"""
    parts = []
    if 'stale' in reasons and f['age'] is not None:
        parts.append(f"资讯数据过期（{f['age']:.1f}h > {FRESH_HOURS}h，产物 {mmdd(f['gen'])} {f['gen'][11:16]}）")
    if 'fails' in reasons and h.get('consecutive_fails'):
        parts.append(f"采集连续失败 {h['consecutive_fails']} 次"
                     + (f"（首败 {h['first_fail'].replace('T', ' ')[5:]}）" if h.get('first_fail') else ''))
    if 'degraded' in reasons:
        parts.append(f"信息源无法访问：{'、'.join(h['degraded'])}（{len(h['degraded'])} 个 ≥3 连败）")
    gap = awake_gap_hours(h, now)
    if h.get('last_run_success') is True and gap is not None and gap > RUN_IDLE_HOURS:
        parts.append(f"采集器 {gap:.1f}h 未运行")
    return '- 触发原因：' + ('；'.join(parts) if parts else '见下（判据命中但无业务描述）')


def root_causes(f, h, reasons, now=None):
    """根因决策表：每条都必须有可指认的证据来源；全不命中就明说「无证据」。"""
    root = []
    if h['driver_mismatch']:
        root.append(h['driver_mismatch'])
    ps = proxy_state()
    if ps.startswith('在运行但'):
        # SEC-2 / LR-SEC-024: 进程在、端口不通 ⇒ 多半是 Gatekeeper 待确认, 这是唯一能报出它的地方
        root.insert(0, f'代理异常：{ps}')
    if 'degraded' in reasons:
        root.append('源降级：' + ' / '.join(h['degraded']) + f'（{len(h["degraded"])} 个源连续失败 ≥3）')

    last_ok, gap = h.get('last_run_success'), awake_gap_hours(h, now)
    if last_ok is False:                                    # 真失败：给 error_kind + 日志末行原文
        det = f"末轮失败（{_short_ts(h.get('last_run_at'))}"
        if h.get('last_error_kind'):
            det += f"・error_kind={h['last_error_kind']}"
        root.append(det + '）')
        ev = log_failure_evidence(now)
        root.append(f'日志末行：{ev}' if ev else '日志 24h 内无失败行（判断依据为 metrics.run_history）')
    elif last_ok is True and gap is not None and gap > RUN_IDLE_HOURS:
        root.append(f"采集器未运行：末轮成功于 {_short_ts(h.get('last_run_at'))}，此后 {gap:.1f}h 无新一轮"
                    f"（间隔 6h・容差 1h；机器睡眠丢槽时属正常形态）")
    elif last_ok is True and 'stale' in reasons:
        root.append('数据未刷新：末轮采集成功但产物未更新（疑似被节流跳过或写盘失败）')
    elif last_ok is None:
        root.append('根因无证据：metrics.run_history 无记录（不猜测）')

    if not root:
        root.append('未命中已知根因：采集器/信源/代理/驱动均未见异常，保留现场待查（日志与 run_history 已核对）')
    return root


def wake_grace_state(now=None):
    """最近一次唤醒时刻（判「长睡刚醒」用）；门不可用 ⇒ 空 dict（不抑制）。"""
    try:
        sys.path.insert(0, str(REPO / 'scripts'))
        from sleep_gate import last_wake as _last_wake            # noqa: PLC0415
        return _last_wake(now=now)
    except Exception as e:                                         # noqa: BLE001
        return {'last_wake_at': '', 'seconds_since': None, 'error': f'门不可用 {type(e).__name__}'}


def sleep_break_state(f, h, reasons, now=None):
    """→ {sleep_break, detail}。

    只抑制「纯数据过期」形态：末轮成功、间隔 > RUN_IDLE_HOURS、且机器在宽限内刚唤醒
    ⇒ 空档是睡眠丢槽，采集器并未停摆。带 fails/degraded 的异常一律照报（宁报不抑）。
    """
    if not reasons or 'fails' in reasons or 'degraded' in reasons:
        return {'sleep_break': False, 'detail': ''}
    gap = awake_gap_hours(h, now)
    if h.get('last_run_success') is not True or gap is None or gap <= RUN_IDLE_HOURS:
        return {'sleep_break': False, 'detail': ''}
    lw = wake_grace_state(now=now)
    secs = lw.get('seconds_since')
    if secs is None or secs < 0 or secs > WAKE_GRACE_HOURS * 3600:
        return {'sleep_break': False, 'detail': ''}
    return {'sleep_break': True,
            'detail': f"唤醒 {secs / 60:.0f} 分钟前（{lw['last_wake_at'][11:]}）・空档 {gap:.1f}h"}


def _trim_deferred(now=None):
    """把 deferred 记账裁剪到「30 天 ∧ 1000 行」，避免无界增长（保留最新）；无变化不写盘。"""
    try:
        if not DEFERRED.exists():
            return
        rows = [ln for ln in DEFERRED.read_text(encoding='utf-8').splitlines() if ln.strip()]
        kept = [ln for ln in rows if not _older_than_days(_at_of(ln), DEFERRED_KEEP_DAYS, now)]
        kept = kept[-DEFERRED_MAX_LINES:]
        if len(kept) != len(rows):
            DEFERRED.write_text('\n'.join(kept) + ('\n' if kept else ''), encoding='utf-8')
    except OSError:
        pass


def _at_of(line):
    try:
        return json.loads(line).get('at') or ''
    except Exception:                                              # noqa: BLE001
        return ''


def _older_than_days(at, days, now=None):
    """`at` 形如 '2026-12-13 09:55'；解析不了 ⇒ 视为不旧（不误删）。"""
    if not at or len(at) < 10:
        return False
    try:
        ts = datetime.strptime(at[:10], '%Y-%m-%d')
    except ValueError:
        return False
    return ((now or datetime.now()) - ts).days > days


def record_deferred(gate, f, reasons, now_s):
    """睡眠抑制记账：一行 JSON，供事后核对「这段时间不是没异常，是没发」。"""
    try:
        DEFERRED.parent.mkdir(parents=True, exist_ok=True)
        with DEFERRED.open('a', encoding='utf-8') as fh:
            fh.write(json.dumps({'at': now_s, 'reason': gate['reason'], 'detail': gate['detail'],
                                 'reasons': list(reasons),
                                 'age_h': None if f['age'] is None else round(f['age'], 1)},
                                ensure_ascii=False) + '\n')
    except OSError:
        pass
    _trim_deferred()


def sleep_gate_state(now=None):
    """睡眠抑制门（判据见 scripts/sleep_gate.py）；模块缺失 ⇒ 不抑制（fail-open）。"""
    try:
        sys.path.insert(0, str(REPO / 'scripts'))
        from sleep_gate import state as _state                     # noqa: PLC0415
        return _state(now=now)
    except Exception as e:                                         # noqa: BLE001
        return {'suppressed': False, 'reason': '', 'detail': f'门不可用 {type(e).__name__}',
                'asleep': False, 'lid_closed': None, 'locked': None}


def build_digest() -> str:
    f, h = snapshot_facts(), health_facts()
    st, dyn, tw = f['stats'], f['dyn'], f['twitter']
    lines = ['📊 LLM Radar 日报', '---', '**今日热点（按日期倒序）**']
    if not f['hotspots']:
        lines.append('1. ❌ 产物不可用（data/snapshot.json 无热点）')
    for i, hh in enumerate(f['hotspots'], 1):
        lines.append(f"{i}. {norm_spacing(hh.get('title'))}（{norm_spacing(hh.get('source'))}・{mmdd(hh.get('date'))}）")
    lines += [
        '---',
        f"- 实体：新增 {st.get('new_this_period', 0)}・更新 {st.get('updated_this_period', 0)}"
        f"（模型 {dyn['llms']} / 公司 {dyn['providers']} / 人物 {dyn['people']} / 工具 {dyn['tools']} 动态）",
        f"- 窗口：热点 {st.get('total_hotspots', 0)}・公司 {st.get('total_providers', 0)}"
        f"・模型 {st.get('total_llms', 0)}・人物 {st.get('total_people', 0)}・工具 {st.get('total_tools', 0)}",
        f"- X 热点：{tw['accounts']} 账号・{tw['tweets']} 条（{tw['hhmm']} 采）",
        f"- 信源：{source_line(h)}",
        f"- 代理：{proxy_state()}",
    ]
    _rec = recovery_line()
    if _rec:
        lines.append(_rec)
    lines += [
        '',
        f"🕒 产物时间 {mmdd(f['gen'])} {f['gen'][11:16]}",
        '---',
        f'来源：cron job {JOB_DIGEST}({job_id(JOB_DIGEST)})',
    ]
    return '\n'.join(lines)


def alert_reasons(f, h):
    reasons = []
    if f['age'] is not None and f['age'] > FRESH_HOURS:
        reasons.append('stale')
    if h['consecutive_fails'] >= FAIL_ALERT:
        reasons.append('fails')
    if len(h['degraded']) >= DEGRADED_ALERT:
        reasons.append('degraded')
    return reasons


def build_alert(f, h, reasons, now=None) -> str:
    lines = ['🔴 LLM Radar 异常', '---', trigger_line(f, h, reasons, now), '**根因分析**']
    lines += [f'- {r}' for r in root_causes(f, h, reasons, now)]
    lines.append(deps_line(now))
    if 'fails' in reasons and h.get('consecutive_fails'):
        lines.append(f"- 本机连续失败 {h['consecutive_fails']} 次"
                     + (f"，首败 {h['first_fail'].replace('T', ' ')[5:]}" if h.get('first_fail') else ''))
    lines += ['- 修复指令：lr reset-health && lr run --force', '---',
              f'来源：cron job {JOB_WATCH}({job_id(JOB_WATCH)})']
    return '\n'.join(lines)


def build_recovery(f, h, since) -> str:
    return '\n'.join([
        '🟢 LLM Radar 已恢复', '---',
        f"- 数据：快照产物 {mmdd(f['gen'])} {f['gen'][11:16]}（{f['age']:.1f}h 前）" if f['age'] is not None else '- 数据：已更新',
        f"- 信源：{source_line(h)}",
        f'- 异常持续：{since} → 现在',
        '---',
        f'来源：cron job {JOB_WATCH}({job_id(JOB_WATCH)})',
    ])


def record_recovery(since, reasons=None, now=None) -> None:
    """恢复不再单独发飞书（CL363 STOP-3，闸 1 判定：①否 ③可逆）。

    2026-11-13 实测：`🟢 LLM Radar 已恢复` 15:55 单独发了一条，而次日 21:00 日报
    本来就会写「数据已更新 / 信源正常」—— 同一事实两条消息。改成记账，日报带一行。
    """
    now = now or datetime.now()
    try:
        data = json.loads(RECOVERIES.read_text(encoding='utf-8')) if RECOVERIES.exists() else []
    except (OSError, ValueError):
        data = []
    if not isinstance(data, list):
        data = []
    data.append({'at': now.strftime('%Y-%m-%d %H:%M'), 'since': since,
                 'reasons': list(reasons or [])})
    data = data[-20:]
    try:
        RECOVERIES.parent.mkdir(parents=True, exist_ok=True)
        RECOVERIES.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding='utf-8')
    except OSError:
        pass


def _duration(since, at):
    """'2026-11-13 14:22' → 同一天内给 '1h33m'；解析不了给空串。"""
    try:
        a = datetime.strptime(str(since), '%Y-%m-%d %H:%M')
        b = datetime.strptime(str(at), '%Y-%m-%d %H:%M')
    except (TypeError, ValueError):
        return ''
    mins = max(0, int((b - a).total_seconds() // 60))
    if mins < 60:
        return f'{mins}m'
    return f'{mins // 60}h{mins % 60:02d}m'


def recovery_line(now=None, hours=RECOVERY_TTL_HOURS) -> str:
    """日报里的一行（没有记录 / 都过期 ⇒ 空串，日报形态不变）。"""
    now = now or datetime.now()
    try:
        data = json.loads(RECOVERIES.read_text(encoding='utf-8')) if RECOVERIES.exists() else []
    except (OSError, ValueError):
        return ''
    if not isinstance(data, list):
        return ''
    recent = []
    for rec in data:
        if not isinstance(rec, dict):
            continue
        try:
            at = datetime.strptime(str(rec.get('at')), '%Y-%m-%d %H:%M')
        except (TypeError, ValueError):
            continue
        if now - at <= timedelta(hours=hours):
            recent.append(rec)
    if not recent:
        return ''
    last = recent[-1]
    span = _duration(last.get('since'), last.get('at'))
    tail = f'（{last["at"][11:16]}{"，持续 " + span if span else ""}）'
    if len(recent) == 1:
        return f'- 告警：已恢复 1 次{tail}'
    return f'- 告警：已恢复 {len(recent)} 次（最近 {last["at"][11:16]}）'


def fingerprint(reasons, h):
    return json.dumps({'r': sorted(reasons), 'd': sorted(h['degraded']),
                       'f': 1 if h['consecutive_fails'] >= FAIL_ALERT else 0,
                       'v': h.get('driver_sig') or ''}, ensure_ascii=False, sort_keys=True)


# ---------- 入口 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--digest', action='store_true')
    ap.add_argument('--alert', action='store_true')
    ap.add_argument('--no-sleep-gate', action='store_true',
                    help='跳过睡眠抑制门（手工/测试用；cron 不要带）')
    args = ap.parse_args()
    try:
        f, h = snapshot_facts(), health_facts()
        if args.digest:
            print(build_digest())
            return 0

        reasons = alert_reasons(f, h)
        prev = {}
        try:
            prev = json.loads(STATE.read_text())
        except Exception:  # noqa: BLE001
            prev = {}
        now_s = datetime.now().strftime('%Y-%m-%d %H:%M')

        if not args.no_sleep_gate:
            gate = sleep_gate_state()
            if gate['suppressed']:
                # D3：睡中/合盖∧锁屏 ⇒ 不发、不改 STATE、不计次，只记一行 deferred
                record_deferred(gate, f, reasons, now_s)
                return 0
            sb = sleep_break_state(f, h, reasons)
            if sb['sleep_break']:
                # 长睡刚醒：空档是睡眠丢槽而非采集器停摆，同样不发、不计次
                record_deferred({'reason': '睡眠断采（唤醒宽限）', 'detail': sb['detail']},
                                f, reasons, now_s)
                return 0

        if not reasons:
            if prev.get('active'):
                # CL363 STOP-3: 恢复不单发；记账后由 21:00 日报带一行
                record_recovery(prev.get('since', '?'), reasons=prev.get('reasons') or [])
                STATE.parent.mkdir(parents=True, exist_ok=True)
                STATE.write_text(json.dumps({'active': False, 'cleared_at': now_s}, ensure_ascii=False))
            return 0

        fp = fingerprint(reasons, h)
        if prev.get('active') and prev.get('fp') == fp:
            return 0  # 同一异常指纹, 静默
        print(build_alert(f, h, reasons))
        STATE.parent.mkdir(parents=True, exist_ok=True)
        STATE.write_text(json.dumps({'active': True, 'fp': fp, 'since': prev.get('since') or now_s,
                                    'reasons': reasons},
                                    ensure_ascii=False))
        return 0
    except Exception as e:  # noqa: BLE001
        print(f'❌ LLM Radar 报告脚本异常 {type(e).__name__}: {e}')
        return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.path.insert(0, str(REPO / 'scripts'))
        from cli_interrupt import emit            # §11 中断收敛（统一出口，与驱动/采集器同源）
        emit('llm-radar-collect-report', sys.argv[1:])
