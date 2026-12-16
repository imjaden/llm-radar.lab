#!/usr/bin/env python3
"""睡眠抑制门：`pmset` 睡眠窗口 或 合盖∧锁屏 ⇒ 此刻不应发消息（D3 口径, 2026-12-12）。

为什么需要它（实测）：
  · 2026-12-10 那条「LLM Radar 异常」是睡眠丢槽的副产品：`metrics.run_history` 里
    12-09 21:43 success=True → 12-10 09:42 才下一轮（gap 12.0h），夜间只有 2–10s DarkWake 窗口。
  · 口径（用户 2026-12-12 裁定）：合盖 ∧ 锁屏 或 pmset 判定睡眠 ⇒ **抑制**（不发、记 deferred、不计次）。
    例外只在别的链路上定义（凭据失效 / 磁盘将满 / 需人裁决），本模块不管。

三个探针都是零依赖、零 sudo：
  · pmset -g log                      → 末事件是 Sleep/DarkWake 且在宽限内 ⇒ 睡中
  · ioreg -r -k AppleClamshellState   → "AppleClamshellState" = Yes ⇒ 合盖
  · ioreg -n Root -d1 -a | plutil -p  → "IOConsoleLocked" => true ⇒ 锁屏
    （pyobjc/Quartz 不可用；CGSessionCopyCurrentDictionary 在 macOS 26 已无该键，实测）
"""

import json
import re
import subprocess
import sys
from datetime import datetime, timezone

DEFAULT_GRACE_MIN = 5          # pmset 末事件在这么多分钟内 ⇒ 视为睡中/刚醒（对齐上游 lib_env_gate）

_PMSET_RE = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}) [+-]\d{4}\s+(?P<ev>Sleep|DarkWake|Wake)\b",
    re.MULTILINE)
_CLAMSHELL_RE = re.compile(r'"AppleClamshellState"\s*=\s*(Yes|No)')
_LOCKED_RE = re.compile(r'"IOConsoleLocked"\s*=>\s*(true|false)')


def _run(cmd, timeout=10):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return p.stdout or ''


def parse_pmset_log(text):
    """→ {last_event, last_at}；解析不到给空 dict（不猜）。"""
    events = [m.groupdict() for m in _PMSET_RE.finditer(text or '')]
    if not events:
        return {}
    last = events[-1]
    return {'last_event': last['ev'], 'last_at': last['ts']}


def sleep_state(run=None, now=None, grace_min=DEFAULT_GRACE_MIN):
    """→ {asleep_or_dark, last_event, last_at, seconds_since, error}。

    `asleep_or_dark=True` = 最后事件是 Sleep/DarkWake 且在宽限窗口内（此刻很可能只有 2 秒可用）。
    """
    run = run or _run
    out = {'asleep_or_dark': False, 'last_event': '', 'last_at': '',
           'seconds_since': None, 'error': ''}
    try:
        text = run(['pmset', '-g', 'log'])
    except Exception as exc:                       # pmset 缺失 / 权限
        out['error'] = f'{type(exc).__name__}: {exc}'
        return out
    parsed = parse_pmset_log(text)
    if not parsed:
        out['error'] = 'pmset 日志无可解析事件'
        return out
    out.update(parsed)
    ref = now or datetime.now(timezone.utc).astimezone()
    try:
        ts = datetime.strptime(parsed['last_at'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=ref.tzinfo)
    except ValueError:
        out['error'] = '时间戳格式异常'
        return out
    delta = (ref - ts).total_seconds()
    out['seconds_since'] = delta
    out['asleep_or_dark'] = parsed['last_event'] in ('Sleep', 'DarkWake') and 0 <= delta <= grace_min * 60
    return out


def last_wake(run=None, now=None):
    """→ {last_wake_at, seconds_since, error}。

    用途：长睡刚醒时，采集空档是「睡眠丢槽」而不是「采集器停摆」——
    只看 gap 会把两者混为一谈（2026-12-13 复查发现的误报面）。
    找不到 Wake 事件就明说，不拿 Sleep 时刻冒充。
    """
    run = run or _run
    out = {'last_wake_at': '', 'seconds_since': None, 'error': ''}
    try:
        text = run(['pmset', '-g', 'log'])
    except Exception as exc:                       # pmset 缺失 / 权限
        out['error'] = f'{type(exc).__name__}: {exc}'
        return out
    wakes = [m.groupdict() for m in _PMSET_RE.finditer(text or '') if m.group('ev') == 'Wake']
    if not wakes:
        out['error'] = 'pmset 日志无 Wake 事件'
        return out
    out['last_wake_at'] = wakes[-1]['ts']
    ref = now or datetime.now(timezone.utc).astimezone()
    try:
        ts = datetime.strptime(out['last_wake_at'], '%Y-%m-%d %H:%M:%S').replace(tzinfo=ref.tzinfo)
    except ValueError:
        out['error'] = '时间戳格式异常'
        return out
    out['seconds_since'] = (ref - ts).total_seconds()
    return out


def asleep_hours_between(start, now=None, run=None):
    """[start, now] 区间内的睡眠小时数（2026-12-16 口径：抵扣「未运行」判据）。

    解析 pmset 全部事件：Sleep/DarkWake 起、Wake 止；区间重叠部分求和。
    读不到 pmset / 解析不到 ⇒ 0.0（不抵扣，宁可照报）。
    """
    ref = now or datetime.now(timezone.utc).astimezone()
    if getattr(start, 'tzinfo', None) is None:
        start = start.replace(tzinfo=ref.tzinfo)
    run = run or _run
    try:
        text = run(['pmset', '-g', 'log'])
    except Exception:                                            # noqa: BLE001
        return 0.0
    evs = []
    for m in _PMSET_RE.finditer(text or ''):
        try:
            ts = datetime.strptime(m.group('ts'), '%Y-%m-%d %H:%M:%S').replace(tzinfo=ref.tzinfo)
        except ValueError:
            continue
        evs.append((ts, m.group('ev')))
    if not evs:
        return 0.0
    evs.sort()
    spans, cur = [], None
    for ts, ev in evs:
        if ev in ('Sleep', 'DarkWake'):
            if cur is None:
                cur = ts
        elif ev == 'Wake' and cur is not None:
            spans.append((cur, ts))
            cur = None
    if cur is not None:
        spans.append((cur, ref))
    total = 0.0
    for a, b in spans:
        lo, hi = max(a, start), min(b, ref)
        if hi > lo:
            total += (hi - lo).total_seconds()
    return round(total / 3600, 2)


def lid_closed(run=None):
    """→ True 合盖 / False 开盖 / None 读不到（不据此判）。"""
    run = run or _run
    try:
        mt = _CLAMSHELL_RE.search(run(['ioreg', '-r', '-k', 'AppleClamshellState', '-d', '4']))
    except Exception:                                            # noqa: BLE001
        return None
    if not mt:
        return None
    return mt.group(1) == 'Yes'


def screen_locked(run=None):
    """→ True 锁屏 / False 未锁 / None 读不到。"""
    run = run or _run
    try:
        out = run(['sh', '-c', 'ioreg -n Root -d1 -a | plutil -p - 2>/dev/null'])
    except Exception:                                            # noqa: BLE001
        return None
    mt = _LOCKED_RE.search(out or '')
    if not mt:
        return None
    return mt.group(1) == 'true'


def state(run=None, now=None, grace_min=DEFAULT_GRACE_MIN):
    """→ {suppressed, reason, asleep, lid_closed, locked, detail}。

    抑制判据（用户口径，**或**关系）：
      ① pmset 末事件 ∈ {Sleep, DarkWake} 且宽限内
      ② 合盖 ∧ 锁屏（两个都为 True；读不到的一侧按 False，宁可不抑制——漏发比误抑更安全）
    """
    run = run or _run
    ss = sleep_state(run=run, now=now, grace_min=grace_min)
    lid = lid_closed(run=run)
    lock = screen_locked(run=run)
    reasons = []
    if ss['asleep_or_dark']:
        reasons.append(f"睡眠（pmset 末事件 {ss['last_event']} {ss['last_at'][11:]}）")
    if lid is True and lock is True:
        reasons.append('合盖 ∧ 锁屏')
    detail = (f"pmset={ss['last_event'] or '?'} {ss['last_at'][11:]}"
              f"・合盖={_tri(lid)}・锁屏={_tri(lock)}")
    if ss['error']:
        detail += f"・pmset 读取异常 {ss['error']}"
    return {'suppressed': bool(reasons), 'reason': ' + '.join(reasons),
            'asleep': ss['asleep_or_dark'], 'lid_closed': lid, 'locked': lock,
            'detail': detail}


def _tri(v):
    return '?' if v is None else ('是' if v else '否')


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    st = state()
    if '--json' in argv:
        print(json.dumps({'command': 'sleep-gate', 'data': st}, ensure_ascii=False))
    else:
        print(('抑制：' + st['reason']) if st['suppressed'] else '可发送（未睡眠、非合盖∧锁屏）')
        print(f"  {st['detail']}")
    return 0


if __name__ == '__main__':
    # 唯一捕获点 (§11.1-1)：文案/退出码同源 cli_interrupt（§11.2），禁手抄第二份
    from cli_interrupt import emit      # 入口段内 import ⇒ 被 importlib 加载时零副作用

    try:
        sys.exit(main())
    except KeyboardInterrupt:
        emit('python3 scripts/sleep_gate.py', sys.argv)
