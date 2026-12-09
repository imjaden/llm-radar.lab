#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
X (Twitter) 热点采集器 — llm-radar 独立采集脚本
================================================
设计: documents/archive/solutions-20260908/x-hotspot-design-v1.3-20260826.md
  §3 采集器 (CLI/登录态/抓取/条数窗口/失败处理/反爬) / §4 数据 schema / §6 入库

CLI 签名 (§3.2):
  python3 scripts/twitter-collector.py            默认 = collect
  python3 scripts/twitter-collector.py --collect  显式采集 (等价默认)
  python3 scripts/twitter-collector.py --login    有头模式打开登录页, 人工登录一次
  python3 scripts/twitter-collector.py --dry-run  只解析配置+探测登录态, 不抓取不写盘
  python3 scripts/twitter-collector.py --attach   attach 到已运行 Chrome (CDP 9222) 采集

退出码 (§3.5):
  0 = 成功 (含部分成功: 写盘 + last_error)
  1 = 抓取失败 (全部失败不写盘, 保留上次) / 配置错误 / 未知参数
  2 = 登录态失效 (需人工重新登录)

环境变量:
  TWITTER_PROFILE_DIR  覆盖 Chrome profile 路径 (默认 cache/twitter-profile/)

依赖: PyYAML (data/twitter-targets.yaml 解析), selenium + Chrome (抓取)
"""

import os
import re
import sys
import json
import time
import subprocess
import urllib.request
import platform
from pathlib import Path
from datetime import datetime, timedelta, timezone

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


# FlClash 探测/就绪唯一真源 = scripts/flclash_proxy.py
# 本文件在 scripts/ 下, 脚本直跑时 sys.path[0] 已是此处; 但测试用 importlib 从别处加载 ⇒ 显式注入一次。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from flclash_proxy import (  # noqa: E402  (须在 sys.path 注入之后)
    ensure_ready as _flclash_ensure_ready,
    is_port_listening as _flclash_is_port_listening,
    is_running as _flclash_is_running,
)


def _is_flclash_running():
    """FlClash 代理是否运行（macOS）。

    非 macOS 恒 True（跳过检测）; 探测异常 → False。
    口径真源: scripts/flclash_proxy.py（精确名 ∪ 应用路径双判据）。
    """
    return _flclash_is_running()


def _flclash_port():
    """就绪端口: 与 wrapper 同一环境变量 `TWITTER_FLCLASH_PORT`（未设 → 返回 None, 走真源默认 `READY_PORT`）。

    Q-1 后端口是**硬门禁**（不再只作用于「要拉起」分支）⇒ 两侧端口必须同源；否则 wrapper 验
    `7899` 通过、采集器再验默认 `7890` 必失败 ⇒ 每轮静默跳过（新增回归：
    `test_flclash_port_env_is_honored`）。
    """
    raw = str(os.environ.get('TWITTER_FLCLASH_PORT', '')).strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        print(f'[twitter-collector] ⚠️  TWITTER_FLCLASH_PORT={raw!r} 非整数, 回退真源默认端口',
              file=sys.stderr)
        return None


def _env_port(name, default):
    """端口 env 安全解析（CL151 §3 坑位: 空串/非数字/越界不得 traceback）。"""
    try:
        n = int(str(os.environ.get(name, '') or default).strip())
    except (TypeError, ValueError):
        return default
    return n if 0 < n < 65536 else default


CDP_PAGE_URL = os.environ.get('TWITTER_CDP_PAGE_URL') or 'https://x.com/home'


def _cdp_page_count(cdp_port, timeout=3.0):
    """CDP /json/list 的 page target 数；不可达返回 None（与「0 个页面」区分）。"""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{cdp_port}/json/list', timeout=timeout) as r:
            targets = json.loads(r.read().decode())
        return sum(1 for t in targets if t.get('type') == 'page')
    except Exception:
        return None


def _ensure_cdp_page(cdp_port, url=None, timeout=10.0):
    """0 page target 时补一个（attach 的硬前提）。返回 (ok, count, action)。

    2026-11-10 事故：Chrome 自更新后以 --no-startup-window 自重启，页面数 0，而 chromedriver
    attach 报 `unable to discover open page` ⇒ 连败 10 轮、twitter.json 停更 24.9h。
    新版 Chrome 建页必须 PUT（GET 回 405）。
    """
    url = url or CDP_PAGE_URL
    n = _cdp_page_count(cdp_port)
    if n is None:
        return False, 0, 'cdp_down'
    if n:
        return True, n, 'reuse'
    try:
        req = urllib.request.Request(f'http://127.0.0.1:{cdp_port}/json/new?{url}', method='PUT')
        with urllib.request.urlopen(req, timeout=max(2, timeout)) as r:
            r.read()
    except Exception:
        return False, 0, 'failed'
    deadline = time.time() + timeout
    while time.time() < deadline:
        n = _cdp_page_count(cdp_port)
        if n:
            return True, n, 'created'
        time.sleep(0.4)
    return False, 0, 'failed'


def _ensure_proxy_ready(timeout=None):
    """确保代理就绪（CL151: 采集入口与 CDP 断连重连两处都调）。

    已在运行 → 验端口后立即复用; 未运行 → `open -g -a FlClash` 并等端口可连。
    超时预算默认沿用真源 READY_TIMEOUT(180s, 对齐上游 verify.wait)。
    Q-2: `TWITTER_PROXY_NO_ENSURE=1`（wrapper 在 `TWITTER_FLCLASH_ENSURE=0` 时注入）⇒ 只探测、不拉起。
    """
    port = _flclash_port()

    def _probe():
        """只探测: 进程 ∧ 端口 (不拉起)。"""
        if not _is_flclash_running():
            return False
        return _flclash_is_port_listening() if port is None else _flclash_is_port_listening(port)

    if str(os.environ.get('TWITTER_PROXY_NO_ENSURE', '')).strip().lower() in ('1', 'true', 'yes'):
        ok = _probe()
        print(f"[twitter-collector] ℹ️  TWITTER_PROXY_NO_ENSURE=1, 只探测不拉起 (端口 {port or '默认'}): "
              f"{'就绪' if ok else '未就绪'}", file=sys.stderr)
        return ok
    try:
        if port is None:
            res = _flclash_ensure_ready() if timeout is None else _flclash_ensure_ready(timeout=timeout)
        else:
            res = (_flclash_ensure_ready(port=port) if timeout is None
                   else _flclash_ensure_ready(port=port, timeout=timeout))
        return bool(res.get('ok'))
    except Exception as e:  # noqa: BLE001  真源不可用时不阻塞采集判定
        print(f'[twitter-collector] ⚠️  代理就绪探测异常: {type(e).__name__}: {e}',
              file=sys.stderr)
        return False


def _notify_login_required():
    """macOS 本地通知: 登录态失效需人工登录 (best-effort, 失败静默)。

    与告警分流同通道（osascript display notification，`llm-radar` 命名空间），不引入飞书/webhook。
    三槽口径与 scripts/llm_radar_alert.py 的 BUSINESS 表一致：title「🔐 llm-radar · X 登录失效」
    / subtitle 说清现状 / message 给可复制命令。触发点: main() 收到 cmd_collect 的 exit 2 (登录墙) 时,
    每轮最多一次。
    """
    if platform.system() != 'Darwin':
        return False
    msg = '影响：X 热点与推文停止更新 · 下一步：lr chrome --wait（已登录浏览器 + ≥1 页面）'
    try:
        r = subprocess.run(
            ['osascript', '-e',
             'display notification "%s" with title "%s" subtitle "%s"'
             % (msg, '🔐 llm-radar · X 登录失效', '登录态已失效 · 需人工扫码')],
            capture_output=True, timeout=5)
        return r.returncode == 0
    except Exception:
        return False


# ===== Constants =====
PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / 'data' / 'twitter-targets.yaml'
DATA_PATH = PROJECT_ROOT / 'data' / 'twitter.json'
DEFAULT_PROFILE_DIR = PROJECT_ROOT / 'cache' / 'twitter-profile'

RETENTION_HOURS = 24       # 条数窗口: 24h 内推文 (D1 1A, REA-1 统一语义)
DEFAULT_MAX_TWEETS = 30    # 每账号默认保留条数 (v1.2: 20→30)
RETENTION = f'{DEFAULT_MAX_TWEETS}/{RETENTION_HOURS}h'   # schema retention 值 ("30/24h")
SCROLLS = 3                # 滚动次数 (保守, 防反爬 §3.6)
SCROLL_DELAY = 2.0         # 每次滚动间隔 (秒)
WAIT_TIMEOUT = 30          # 等待主时间线超时 (秒)
TOLERANCE_MINUTES = 5      # 24h 窗口过滤容差 (now+5min, 时钟偏差)
CHALLENGE_BACKOFF_SEC = 2.0     # CL012: 每次验证挑战后的退避基数(×连击数, 上限见下)
CHALLENGE_BACKOFF_CAP = 10.0    # CL012: 单次退避上限

LOGIN_WAIT_SECONDS = 600   # --login 轮询上限 (10 分钟)

COMMIT_MSG = 'auto-push@llm-radar: update twitter ({} changes)'
LOGIN_HINT = '需要人工重新登录: python3 scripts/twitter-collector.py --login'

USAGE = """用法:
  python3 scripts/twitter-collector.py            默认 = collect (30/24h 窗口推文)
  python3 scripts/twitter-collector.py --collect  显式采集 (等价默认)
  python3 scripts/twitter-collector.py --login    有头模式打开登录页, 人工登录一次
  python3 scripts/twitter-collector.py --dry-run  只解析配置+探测登录态, 不抓取不写盘
  python3 scripts/twitter-collector.py --attach   attach 到已运行 Chrome (CDP 9222) 采集, 复用其登录态

退出码: 0=成功(含部分成功) / 1=抓取失败或配置错误 / 2=登录态失效"""


# ===== 配置解析 (§3.1) =====

class ConfigError(Exception):
    """twitter-targets.yaml 配置错误 (硬错误, 不静默跳过, exit 1)。"""


def parse_config(text):
    """解析 twitter-targets.yaml 文本 → 规范化 targets 列表 (纯函数, 可单测)。

    - name/handle/url 必填 (缺失/非字符串 → ConfigError)
    - enabled 默认 true, max_tweets 默认 30 (<=0 视为默认)
    - 空文件/空配置 → []
    """
    if yaml is None:
        raise ConfigError('PyYAML 未安装: pip3 install pyyaml')
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as e:
        raise ConfigError(f'YAML 解析失败: {e}')
    if data is None:
        return []
    if not isinstance(data, dict):
        raise ConfigError('配置根必须是对象 (含 targets 列表)')
    raw = data.get('targets', [])
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise ConfigError('targets 必须是列表')
    targets = []
    for i, item in enumerate(raw):
        if not isinstance(item, dict):
            raise ConfigError(f'targets[{i}] 必须是对象')
        name, handle, url = item.get('name'), item.get('handle'), item.get('url')
        missing = [k for k, v in (('name', name), ('handle', handle), ('url', url))
                   if not isinstance(v, str) or not v.strip()]
        if missing:
            raise ConfigError(f'targets[{i}] 缺少必填字段: {", ".join(missing)}')
        try:
            max_tweets = int(item.get('max_tweets') or DEFAULT_MAX_TWEETS)
        except (TypeError, ValueError):
            raise ConfigError(f'targets[{i}] max_tweets 必须是整数')
        if max_tweets <= 0:
            max_tweets = DEFAULT_MAX_TWEETS
        targets.append({
            'name': name.strip(),
            'handle': handle.strip(),
            'url': url.strip(),
            'enabled': bool(item.get('enabled', True)),
            'max_tweets': max_tweets,
        })
    return targets


def load_config(path=None):
    """读配置文件 → parse_config。读取失败 → ConfigError (exit 1)。

    path=None 时读模块全局 CONFIG_PATH (运行时取值, 便于测试 monkeypatch)。
    """
    p = Path(path) if path is not None else Path(CONFIG_PATH)
    try:
        text = p.read_text(encoding='utf-8')
    except OSError as e:
        raise ConfigError(f'读取配置失败: {p} ({e})')
    return parse_config(text)


# ===== 时间处理 (O-1: 统一 UTC Z 存储) =====

def _to_utc_dt(value):
    """ISO 时间值 (含 Z / 偏移) → 带时区 datetime (UTC); 解析失败 → None"""
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError):
        return None


def utc_now_str():
    """当前 UTC 时间, schema Z 格式: 2026-08-25T01:00:00Z"""
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def parse_posted_at(value):
    """time[datetime] ISO 值 → UTC Z 字符串; 解析失败 → None"""
    dt = _to_utc_dt(value)
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ') if dt else None


# ===== 条数窗口 (D1 1A, §3.4 步骤5, REA-1 统一语义) =====

def within_window(posted_at, now=None, window_hours=RETENTION_HOURS,
                  tolerance_minutes=TOLERANCE_MINUTES):
    """posted_at 是否在 [now - window_hours, now + tolerance] 窗口内。

    O-2: 允许未来 5 分钟 (时钟偏差); 更远的未来视为异常丢弃。
    边界: 恰好在窗口起点 (now - window_hours) 保留 (=24h 整点视为 24h 内)。
    """
    dt = _to_utc_dt(posted_at)
    if dt is None:
        return False
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    lower = now - timedelta(hours=window_hours)
    upper = now + timedelta(minutes=tolerance_minutes)
    return lower <= dt <= upper


def apply_retention(tweets, now=None, max_tweets=DEFAULT_MAX_TWEETS,
                    retention_hours=RETENTION_HOURS,
                    tolerance_minutes=TOLERANCE_MINUTES):
    """条数窗口三规则 (§3.4 步骤5, REA-1):

      a. 24h 内 >max_tweets 条 → 全保留 (24h 内所有, 不截断);
      b. 24h 内 ≤max_tweets 条 → 保留全部 24h 内 + 24h 外按时间倒序补足至 max_tweets;
      c. 总推文 <max_tweets 条 → 全部保留。

    边界: 恰好 max_tweets 条 → 全保留; 恰好 24h 整点视为 24h 内。
    无 posted_at / 超出容差的未来推文丢弃 (继承 filter_window 语义)。
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    lower = now - timedelta(hours=retention_hours)
    upper = now + timedelta(minutes=tolerance_minutes)
    inner, outer = [], []
    for t in tweets:
        dt = _to_utc_dt(t.get('posted_at'))
        if dt is None:
            continue
        if dt < lower:
            outer.append(t)
        elif dt <= upper:
            inner.append(t)
        # dt > upper → 未来异常, 丢弃
    key = lambda t: _to_utc_dt(t.get('posted_at')).timestamp()
    inner.sort(key=key, reverse=True)
    outer.sort(key=key, reverse=True)
    n = max(1, int(max_tweets or DEFAULT_MAX_TWEETS))
    if len(inner) > n:
        return inner                       # 规则 a
    if len(inner) + len(outer) <= n:
        return inner + outer               # 规则 c (=n 边界全保留)
    return inner + outer[:n - len(inner)]  # 规则 b


# ===== 去重 (O-3) =====

def dedup_tweets(tweets):
    """单次抓取内 tweet id 去重 (O-3, 滚动防重复); 无 id 推文保留。"""
    seen = set()
    out = []
    for t in tweets:
        tid = t.get('id')
        if tid:
            if tid in seen:
                continue
            seen.add(tid)
        out.append(t)
    return out


# ===== DOM 解析 (纯函数, 供单测与实抓共用 §3.4) =====

RE_STATUS_ID = re.compile(r'/status/(\d+)')
RE_VIEWS = re.compile(r'([\d,]+)\s*(?:views|次查看)', re.I)
RE_REPLIES = re.compile(r'([\d,]+)\s*(?:repl\w+|回复)', re.I)
RE_RETWEETS = re.compile(r'([\d,]+)\s*(?:repost\w*|retweet\w*|转推|转帖)', re.I)
RE_LIKES = re.compile(r'([\d,]+)\s*(?:likes?|喜欢|赞)', re.I)


def _num_from_label(label, pattern):
    """从 aria-label 提取数字; 无匹配/非数字 → None"""
    if not label:
        return None
    m = pattern.search(label)
    if not m:
        return None
    digits = m.group(1).replace(',', '')
    if not digits.isdigit():
        return None
    return int(digits)


def _extract_forward_author(soup):
    """转推/引用内层原推文作者 (D2 2C, §3.4 步骤4)。

    优先级: 最后一个 /status/ 链接路径 → handle;
    回退: 头像 alt ('X's profile picture') → 显示名; 最终 'unknown'。
    """
    for a in reversed(soup.select('a[href*="/status/"]')):
        href = a.get('href') or ''
        m = re.search(r'/([^/]+)/status/\d+', href)
        if m:
            return m.group(1).lstrip('@')
    for img in soup.select('img[alt]'):
        alt = img.get('alt') or ''
        m = re.search(r"(.+?)'s profile picture", alt)
        if m:
            return m.group(1).strip()
    return 'unknown'


def parse_tweet_html(html, handle=''):
    """纯函数: 从 tweet article 的 outerHTML 提取字段 (§3.4 步骤4)。

    字段缺失置 null (不省略键); 多级 fallback; 任何解析失败不抛异常。
    forward (D2 2C): retweet/quote 检测 → 外层 tweetText (可空) + 内层原推文
    tweetText + 作者; forward 格式 `by @{作者}: {原推文}`; 非转发 → None。
    """
    tweet = {'id': None, 'text': None, 'forward': None, 'posted_at': None,
             'url': None, 'views': None, 'replies': None, 'retweets': None,
             'likes': None, 'images': None}
    if not html:
        return tweet
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return tweet
    soup = BeautifulSoup(html, 'html.parser')

    # id + url: a[href*="/status/"] (规范化为 https://x.com/{handle}/status/{id})
    status_id = None
    for a in soup.select('a[href*="/status/"]'):
        m = RE_STATUS_ID.search(a.get('href') or '')
        if m:
            status_id = m.group(1)
            break
    if status_id:
        tweet['id'] = status_id
        h = (handle or '').strip().lstrip('@')
        if h:
            tweet['url'] = f'https://x.com/{h}/status/{status_id}'

    # text + forward: retweet/quote 检测 (转推标记 socialContext / 嵌套 tweetText ≥2)
    text_els = soup.select('[data-testid="tweetText"]')
    social = soup.select_one('[data-testid="socialContext"]')
    is_retweet = bool(social) and bool(
        re.search(r'(?:转推|repost|retweet)', social.get_text(' ', strip=True), re.I))
    is_quote = len(text_els) >= 2
    if is_retweet or is_quote:
        # 内层原推文 = 最后一个 tweetText; 外层 = 第一个 (纯转推无外层 → None)
        inner_text = text_els[-1].get_text(' ', strip=True) if text_els else None
        outer_text = text_els[0].get_text(' ', strip=True) if len(text_els) >= 2 else None
        tweet['text'] = outer_text      # 转发且无外层文本 → null (§4)
        if inner_text:
            author = _extract_forward_author(soup)
            tweet['forward'] = f'by @{author}: {inner_text}'
    else:
        if text_els:
            tweet['text'] = text_els[0].get_text(' ', strip=True)
        else:
            card_text = soup.get_text(' ', strip=True)
            tweet['text'] = card_text[:500] if card_text else None

    # posted_at: time[datetime] (第一个 = 外层/本条推文时间)
    t = soup.select_one('time[datetime]')
    if t is not None:
        tweet['posted_at'] = parse_posted_at(t.get('datetime'))

    # views: 任意 aria-label 匹配 "N views" / "N 次查看" (英文优先, 中文兜底)
    for el in soup.select('[aria-label]'):
        v = _num_from_label(el.get('aria-label'), RE_VIEWS)
        if v is not None:
            tweet['views'] = v
            break

    # replies / retweets / likes: 底部按钮 aria-label (逐项正则, 中文兜底)
    for sel, key, pat in (('[data-testid="reply"]', 'replies', RE_REPLIES),
                          ('[data-testid="retweet"]', 'retweets', RE_RETWEETS),
                          ('[data-testid="like"]', 'likes', RE_LIKES)):
        el = soup.select_one(sel)
        if el is not None:
            tweet[key] = _num_from_label(el.get('aria-label'), pat)

    # images: img[src*="pbs.twimg.com/media/"]
    imgs = [img.get('src') for img in soup.select('img[src*="pbs.twimg.com/media/"]')
            if img.get('src')]
    tweet['images'] = imgs or None

    return tweet


# ===== 结果判定 (§3.5 RIG-1 四场景) =====

def build_last_error(failed_results):
    """部分成功: last_error = 'name: reason; ...' 或 None (无失败时清空)。"""
    parts = []
    for r in failed_results:
        tgt = r.get('target') or {}
        name = tgt.get('name') or tgt.get('handle') or '?'
        parts.append(f'{name}: {r.get("error") or "未知错误"}')
    return '; '.join(parts) if parts else None


def evaluate_results(results, login_wall=False):
    """纯函数: 各 target 结果 → (write, last_error, exit_code) (§3.5)。

    results: [{'target': {...}, 'tweets': [...], 'error': str|None}]
    全部成功(≥1 target 有数据) → 写盘 + last_error 清空 + 0
    部分成功               → 写盘(含成功 target) + last_error + 0
    全部失败 / 全部无数据   → 不写盘(保留上次) + 1
    登录态失效             → 不写盘 + 2
    """
    if login_wall:
        return (False, None, 2)
    ok = [r for r in results if r.get('tweets')]
    failed = [r for r in results if r.get('error')]
    if ok:
        return (True, build_last_error(failed), 0)
    return (False, None, 1)


# ===== Schema / 写盘 (§4) =====

def build_document(targets, retention=RETENTION, last_error=None,
                   generated_at=None):
    """构造 twitter.json 文档: 缺失键用 null, 不省略 (前端渲染稳定)。

    schema (RIG-1): window_hours → retention (语义 "30/24h", §4)。
    """
    return {
        'generated_at': generated_at or utc_now_str(),
        'retention': retention,
        'targets': targets,
        'last_error': last_error,
    }


def target_doc(target, tweets):
    """成功 target → schema 中的 target 对象"""
    return {'name': target['name'], 'handle': target['handle'],
            'url': target['url'], 'tweets': tweets}


def _load_previous_document(path=DATA_PATH):
    """读上一轮 twitter.json（缺失/损坏 ⇒ None，调用方按"无历史"处理）。"""
    try:
        return json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return None


def merge_document(new_doc, old_doc):
    """本轮结果 + 上轮文档 → 完整文档（CL012，防「部分成功削掉其它账号」）。

    背景（2026-11-09 实测）：force 轮 9/10 账号遇 cf-challenge，旧实现只把
    **成功** 的 target 写进 doc ⇒ twitter.json 从 10 账号/300 条掉到 1 账号/30 条，
    且已 auto-push 到线上（当日已 revert）。

    规则:
      · 本轮抓到数据的 target → 用新数据（新 doc 为准）；
      · 本轮失败的 target → 保留上轮 tweets，并标 `stale: True`（附加键，前端可忽略）；
      · 上轮有、本轮缺的 target → 同上保留（顺序沿用上轮，避免前端顺序抖动）；
      · 上轮没有的 target → 追加；
      · 有保留项时写顶层 `stale_targets: [handle, ...]` 供排查。
    """
    if not old_doc:
        return new_doc
    new_by_handle = {t.get('handle'): t for t in (new_doc.get('targets') or []) if t.get('handle')}
    merged, stale = [], []
    for old_t in old_doc.get('targets') or []:
        handle = old_t.get('handle')
        if not handle:
            continue
        if handle in new_by_handle:
            merged.append(new_by_handle.pop(handle))
        elif old_t.get('tweets'):
            merged.append({**old_t, 'stale': True})
            stale.append(handle)
    merged.extend(new_by_handle.values())
    out = {**new_doc, 'targets': merged}
    if stale:
        out['stale_targets'] = stale
    return out


def write_document(doc, path=DATA_PATH):
    """原子写盘 twitter.json (tmp + os.replace)。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.tmp')
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + '\n',
                   encoding='utf-8')
    os.replace(tmp, path)


# ===== 入库 (§6 REA-1, X-REV-2) =====

def _git_run(*args, timeout=60):
    """git 子进程封装 (list-form, 禁 shell=True)。返回 CompletedProcess 不抛异常。"""
    try:
        return subprocess.run(['git', *args], cwd=str(PROJECT_ROOT),
                              capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError) as e:
        return subprocess.CompletedProcess(['git', *args], 125, '', str(e))


def commit_and_push(tweet_count):
    """采集成功后自带 commit + push (REA-1)。

    X-REV-2: git add 范围限定 data/twitter.json (勿 git add -A 顺带);
    push 失败仅记 stderr/cron 日志 (last_error 仅在写盘时更新, 不自相矛盾),
    不重试轰炸, 下一轮自动再试。
    """
    msg = COMMIT_MSG.format(tweet_count)
    r = _git_run('add', str(DATA_PATH))
    if r.returncode != 0:
        print(f'[twitter-collector] ❌ git add 失败: {(r.stderr or "").strip()[:200]}',
              file=sys.stderr)
        return False
    r = _git_run('commit', '-m', msg)
    if r.returncode != 0:
        err = (r.stderr or '').strip()
        if 'nothing to commit' in err:
            print('[twitter-collector] ℹ️  twitter.json 无变更, 跳过 push')
        else:
            print(f'[twitter-collector] ❌ git commit 失败: {err[:200]}',
                  file=sys.stderr)
        return False
    print(f'[twitter-collector] ✅ commit: {msg}')
    r = _git_run('push')
    if r.returncode != 0:
        print(f'[twitter-collector] ⚠️  push 失败 (下轮自动重试): '
              f'{(r.stderr or "").strip()[:200]}', file=sys.stderr)
        return False
    print('[twitter-collector] ✅ push 成功')
    return True


# ===== Profile 互斥锁 (O-5: --login 与 cron 并发保护) =====

class ProfileLock:
    """cache/twitter-profile/.collector.lock pidfile 互斥 (防双 Chrome 实例)。"""

    def __init__(self, profile_dir):
        self.path = Path(profile_dir) / '.collector.lock'

    def acquire(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if self.path.exists():
                try:
                    pid = int(self.path.read_text().strip())
                    os.kill(pid, 0)  # 存活检查; 进程不存在 → ProcessLookupError
                    print(f'[twitter-collector] ❌ 另一个采集/登录进程正在运行 '
                          f'(pid={pid}), 退出', file=sys.stderr)
                    return False
                except (ValueError, ProcessLookupError):
                    pass  # 残留锁, 覆盖
            self.path.write_text(str(os.getpid()))
            return True
        except OSError:
            return True  # 锁失败 best-effort, 不阻断

    def release(self):
        try:
            if self.path.exists() and self.path.read_text().strip() == str(os.getpid()):
                self.path.unlink()
        except OSError:
            pass


# ===== Selenium 层 (§3.3/3.4/3.6) =====

class LoginWallError(Exception):
    """登录态失效 (exit 2)"""


class ChallengeError(Exception):
    """验证挑战 (cf-challenge / Something went wrong, 跳过本轮)"""


class FetchError(Exception):
    """抓取失败 (单 target)"""


def _target_major(cdp_port=None):
    """从 CDP /json/version 读目标 Chrome 主版本（读不到 → None）。"""
    if not cdp_port:
        return None
    import urllib.request
    try:
        with urllib.request.urlopen(
                f'http://127.0.0.1:{cdp_port}/json/version', timeout=2) as r:
            return int(json.load(r).get('Browser', '').split('/')[-1].split('.')[0])
    except Exception:
        return None


def _driver_major(path):
    """实跑 `<driver> --version` 取主版本（LR-CDG-008: 注入路径也要复核, 不能 100% 托付 manager）。"""
    try:
        p = subprocess.run([str(path), '--version'], capture_output=True, text=True, timeout=20)
        mt = re.search(r'ChromeDriver\s+(\d+)\.', (p.stdout or '') + (p.stderr or ''))
        return int(mt.group(1)) if mt else None
    except Exception:
        return None


def _resolve_chromedriver(cdp_port=None):
    """定位 chromedriver 可执行文件 → (路径|None, 来源说明)。

    目的: attach 模式显式传 Service(...), 绕开 Selenium Manager 的版本匹配 stall
    (SKILL 故障排查 #2: 9222 活着, 但 attach 可卡数分钟)。优先级:
      TWITTER_CHROMEDRIVER 环境变量 > PATH > Selenium Manager 缓存(~/.cache/selenium) >
      webdriver-manager 缓存(~/.wdm)
    版本: 优先「与目标 Chrome 同 major」的最高 patch (major 从 CDP /json/version 读; 读不到取最高版本)。
    LR-CDG-008: 注入路径也**实跑 --version 复核** main major（manager 判错时不能把 X 采集一起带错）;
    复核不过 → 落到后面的缓存扫描。
    """
    import glob
    import shutil

    major = _target_major(cdp_port)

    env_path = os.environ.get('TWITTER_CHROMEDRIVER')
    if env_path and Path(env_path).is_file():
        env_major = _driver_major(env_path)
        if env_major is None:
            print(f'[twitter-collector] ⚠️  TWITTER_CHROMEDRIVER 无法读出主版本, 跳过: {env_path}',
                  file=sys.stderr)
        elif major is not None and env_major != major:
            print(f'[twitter-collector] ⚠️  TWITTER_CHROMEDRIVER 主版本 {env_major} ≠ 目标 Chrome {major}, '
                  f'回退缓存扫描: {env_path}', file=sys.stderr)
        else:
            return env_path, 'env:TWITTER_CHROMEDRIVER'
    on_path = shutil.which('chromedriver')
    if on_path:
        # RIG-4: PATH 分支同样要复核主版本 —— 否则注入被拒后照样会把 PATH 上的旧驱动用起来
        path_major = _driver_major(on_path)
        if path_major is None:
            print(f'[twitter-collector] ⚠️  PATH 上的 chromedriver 无法读出主版本, 跳过: {on_path}',
                  file=sys.stderr)
        elif major is not None and path_major != major:
            print(f'[twitter-collector] ⚠️  PATH 上的 chromedriver 主版本 {path_major} ≠ 目标 Chrome {major}, '
                  f'继续扫缓存: {on_path}', file=sys.stderr)
        else:
            return on_path, 'PATH'

    home = Path.home()
    cands = []
    for pat in ('.cache/selenium/chromedriver/*/*/chromedriver',
                '.wdm/drivers/chromedriver/*/*/chromedriver-*/chromedriver',
                '.wdm/drivers/chromedriver/*/*/chromedriver'):
        cands += [p for p in glob.glob(str(home / pat)) if os.access(p, os.X_OK)]
    if not cands:
        return None, 'none'

    def vkey(path):
        found = re.findall(r'\d+\.\d+\.\d+\.\d+', path)
        return tuple(int(x) for x in found[-1].split('.')) if found else (0, 0, 0, 0)

    if major:
        same = [p for p in cands if vkey(p)[0] == major]
        if same:
            return max(same, key=vkey), f'selenium-cache(chrome-major={major})'
    return max(cands, key=vkey), 'selenium-cache(newest)'


def start_driver(profile_dir, headed=False, cdp_port=None):
    """启动 Chrome (持久化 profile + headless=new / 有头)。selenium 惰性导入。

    cdp_port: attach 到已运行 Chrome (--attach, CDP 调试端口), 复用其登录态;
    不传 user-data-dir/headless/自动化参数 (真 Chrome 无自动化特征, 登录不受拦)。
    """
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    opts = Options()
    if cdp_port:
        opts.debugger_address = f'127.0.0.1:{cdp_port}'
        hint = (f'请先启动: bash scripts/twitter-collector-cron.sh (或手动: lr chrome)')
        drv_path, drv_src = _resolve_chromedriver(cdp_port)
        kwargs = {}
        if drv_path:
            from selenium.webdriver.chrome.service import Service
            kwargs['service'] = Service(executable_path=drv_path)
        try:
            driver = webdriver.Chrome(options=opts, **kwargs)
        except Exception as e:
            if not kwargs:
                raise FetchError(f'无法连接调试 Chrome (127.0.0.1:{cdp_port}): '
                                 f'{str(e)[:120]}. {hint}')
            print(f'[twitter-collector] ⚠️  显式 chromedriver 不可用 ({drv_src}: '
                  f'{str(e)[:80]}), 回退 Selenium Manager', file=sys.stderr)
            try:
                driver = webdriver.Chrome(options=opts)
            except Exception as e2:
                raise FetchError(f'无法连接调试 Chrome (127.0.0.1:{cdp_port}): '
                                 f'{str(e2)[:120]}. {hint}')
        print(f'[twitter-collector] chromedriver: {drv_path or "Selenium Manager"} ({drv_src})')
        return driver
    opts.add_argument(f'--user-data-dir={Path(profile_dir)}')
    if not headed:
        opts.add_argument('--headless=new')
    opts.add_argument('--no-sandbox')
    opts.add_argument('--disable-dev-shm-usage')
    opts.add_argument('--disable-gpu')
    opts.add_argument('--window-size=1280,900')
    opts.add_argument('--blink-settings=imagesEnabled=false')
    opts.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                      'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36')
    opts.add_argument('--disable-blink-features=AutomationControlled')
    opts.add_experimental_option('excludeSwitches', ['enable-automation'])
    opts.add_experimental_option('useAutomationExtension', False)
    driver = webdriver.Chrome(options=opts)
    try:
        # 隐藏 navigator.webdriver 自动化特征 (X/Google 登录拦截修复)
        driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {
            'source': 'Object.defineProperty(navigator,"webdriver",{get:()=>undefined});'
        })
    except Exception:
        pass
    return driver


def detect_login_wall(driver):
    """登录墙检测 (§3.3): URL 重定向 /login 或页面出现登录入口。

    异常 → True (fail-safe, 宁可不抓也不反复撞墙)。
    """
    try:
        url = driver.current_url or ''
        if re.search(r'/(?:login|i/flow/login)', url):
            return True
        if driver.find_elements('css selector',
                                'a[href="/login"], [data-testid="loginButton"]'):
            return True
    except Exception:
        return True
    return False


def detect_challenge(driver):
    """验证挑战检测 (§3.6): cf-challenge / Something went wrong → 跳过本轮。"""
    try:
        html = driver.page_source or ''
        return any(m in html for m in ('cf-challenge', 'Something went wrong',
                                       'Request failed'))
    except Exception:
        return False


def fetch_target(driver, target, retention_hours=RETENTION_HOURS, scrolls=SCROLLS,
                 scroll_delay=SCROLL_DELAY, wait_timeout=WAIT_TIMEOUT, now=None):
    """抓取单个 target 30/24h 窗口内推文 (§3.4)。

    返回 tweets (去重 + 条数窗口 apply_retention)。
    登录墙 → LoginWallError; 验证挑战 → ChallengeError; 超时/无元素 → FetchError。
    """
    driver.get(target['url'])
    articles = []
    deadline = time.monotonic() + wait_timeout
    while time.monotonic() < deadline:
        if detect_login_wall(driver):
            raise LoginWallError('登录墙')
        if detect_challenge(driver):
            raise ChallengeError('验证挑战 (cf-challenge / Something went wrong)')
        articles = driver.find_elements('css selector', 'article[data-testid="tweet"]')
        if articles:
            break
        time.sleep(2)
    if not articles:
        vis = '?'
        cur = '?'
        try:
            vis = driver.execute_script('return document.visibilityState') or '?'
        except Exception:
            pass
        try:
            cur = driver.current_url or '?'
        except Exception:
            pass
        if vis == 'hidden':
            hint = ('页面处于 hidden (窗口被最小化/隐藏) ⇒ 首屏不渲染, 采集必然为空; '
                    '请保持窗口 visible (副屏小窗), 不要最小化')
        else:
            hint = '可能页面结构变化、登录态异常或风控'
        raise FetchError(f'未找到 tweet 元素: {hint} (url={cur}, visibility={vis})')

    # 首屏解析 (X 虚拟列表滚动后会回收首屏 DOM — 最新推文必须先抓)
    tweets = []
    for el in articles:
        try:
            html = el.get_attribute('outerHTML') or ''
        except Exception:
            continue
        tweets.append(parse_tweet_html(html, target['handle']))

    # 滚动加载 (动态: 达 max_tweets 提前停 / 连续 2 次无新增停 / 上限 12 次)
    # CL-SEC20 实测: 静态 3 次仅 ~11 条, 不足 30 条窗口 (设计 §8 风险预案)。
    max_scrolls = max(int(scrolls), 12)
    no_new = 0
    for _ in range(max_scrolls):
        unique_ids = {t['id'] for t in tweets if t.get('id')}
        if unique_ids and len(unique_ids) >= int(
                target.get('max_tweets', DEFAULT_MAX_TWEETS)):
            break
        try:
            driver.execute_script('window.scrollTo(0, document.body.scrollHeight);')
        except Exception:
            pass
        time.sleep(scroll_delay)
        before = len(tweets)
        try:
            more = driver.find_elements('css selector', 'article[data-testid="tweet"]')
        except Exception:
            more = []
        for el in more:
            try:
                html = el.get_attribute('outerHTML') or ''
            except Exception:
                continue
            tweets.append(parse_tweet_html(html, target['handle']))
        if len(tweets) == before:
            no_new += 1
            if no_new >= 2:
                break
        else:
            no_new = 0
    if detect_challenge(driver):
        raise ChallengeError('验证挑战 (cf-challenge / Something went wrong)')

    tweets = dedup_tweets(tweets)
    tweets = apply_retention(tweets, now=now, retention_hours=retention_hours,
                             max_tweets=target.get('max_tweets', DEFAULT_MAX_TWEETS))
    return tweets


# ===== 命令实现 =====

def cmd_login(profile_dir):
    """--login: 有头模式打开登录页, 人工登录一次 (O-11)。

    完成判定: 轮询 auth_token cookie (每 2s, 上限 10 分钟);
    用户提前关窗 → 视为完成, 用 headless 校验登录态。
    """
    lock = ProfileLock(profile_dir)
    if not lock.acquire():
        return 1
    driver = None
    try:
        driver = start_driver(profile_dir, headed=True)
        driver.get('https://x.com/login')
        print('[twitter-collector] 请在浏览器中登录 X; 完成后本程序自动检测并退出')
        deadline = time.monotonic() + LOGIN_WAIT_SECONDS
        confirmed = False
        while time.monotonic() < deadline:
            time.sleep(2)
            try:
                cookies = driver.get_cookies()
            except Exception:
                break  # 用户关闭窗口 → 交由下方 headless 校验
            if any(c.get('name') == 'auth_token' for c in cookies):
                confirmed = True
                print('[twitter-collector] ✅ 检测到登录 cookie, 登录完成')
                break
        if not confirmed:
            try:
                driver.quit()
            except Exception:
                pass
            driver = None
            print('[twitter-collector] 未在窗口内确认, 校验登录态...')
            driver = start_driver(profile_dir, headed=False)
            driver.get('https://x.com/home')
            time.sleep(4)
            if detect_login_wall(driver):
                print(f'[twitter-collector] ❌ 未检测到登录态: {LOGIN_HINT}',
                      file=sys.stderr)
                return 1
            print('[twitter-collector] ✅ 登录态校验通过')
        return 0
    except Exception as e:
        print(f'[twitter-collector] ❌ --login 失败: {e}', file=sys.stderr)
        return 1
    finally:
        try:
            if driver:
                driver.quit()
        except Exception:
            pass
        lock.release()


def cmd_dry_run(targets, profile_dir):
    """--dry-run: 只解析配置 + 探测登录态, 不抓取不写盘。exit 0/1/2。"""
    print(f'[twitter-collector] 配置解析成功: {len(targets)} 个启用目标')
    for t in targets:
        print(f'  - {t["name"]} (@{t["handle"]}) {t["url"]}  max_tweets={t["max_tweets"]}')
    lock = ProfileLock(profile_dir)
    if not lock.acquire():
        return 1
    try:
        driver = start_driver(profile_dir, headed=False)
        try:
            probe_url = targets[0]['url']
            print(f'[twitter-collector] 探测登录态: {probe_url}')
            driver.get(probe_url)
            time.sleep(4)
            if detect_login_wall(driver):
                print(f'[twitter-collector] ❌ 登录态失效: {LOGIN_HINT}',
                      file=sys.stderr)
                return 2
            if detect_challenge(driver):
                print('[twitter-collector] ⚠️  登录态有效, 但页面出现验证挑战 '
                      '(采集可能受限)')
            else:
                print('[twitter-collector] ✅ 登录态有效')
            return 0
        finally:
            try:
                driver.quit()
            except Exception:
                pass
    except Exception as e:
        print(f'[twitter-collector] ❌ 登录态探测失败: {e}', file=sys.stderr)
        return 1
    finally:
        lock.release()


def cmd_collect(targets, profile_dir, cdp_port=None):
    """--collect (默认): 抓取 → 判定 → 写盘 → commit+push。"""
    lock = ProfileLock(profile_dir)
    if not lock.acquire():
        return 1
    driver = None
    try:
        # CL015: attach 前先确保 page target 存在。0 页时 chromedriver 必然报
        # `unable to discover open page`，且 start_driver 会先回退 Selenium Manager（实测 stall 数分钟），
        # 所以补页必须发生在 attach **之前**，而不是等 FetchError 分支。
        if cdp_port:
            page_n = _cdp_page_count(cdp_port)
            if page_n == 0:
                ok, n, act = _ensure_cdp_page(cdp_port)
                print(f'[twitter-collector] ⚠️  page target=0 ⇒ 补页 {act}（page={n}）')
        try:
            driver = start_driver(profile_dir, headed=False, cdp_port=cdp_port)
        except FetchError as e:
            # CL151: CDP 断连重连点 —— 先确保代理就绪, 再重试一次 attach
            # CL015: attach 失败且 page target=0 时先补一个页面（Chrome 自更新后会丢页面）
            if cdp_port:
                page_n = _cdp_page_count(cdp_port)
                if page_n == 0:
                    ok, n, act = _ensure_cdp_page(cdp_port)
                    print(f'[twitter-collector] ⚠️  page target=0 ⇒ 补页 {act}（page={n}）')
            if not cdp_port or not _ensure_proxy_ready():
                print(f'[twitter-collector] ❌ {e}', file=sys.stderr)
                return 1
            print('[twitter-collector] ℹ️  代理已就绪, 重试 attach 调试 Chrome…')
            try:
                driver = start_driver(profile_dir, headed=False, cdp_port=cdp_port)
            except FetchError as e2:
                print(f'[twitter-collector] ❌ 代理就绪后仍无法连接调试 Chrome: {e2}',
                      file=sys.stderr)
                return 1
        results = []
        login_wall = False
        challenge_streak = 0          # RIG-2: 连续验证挑战计数
        for t in targets:
            print(f'[twitter-collector] 抓取: {t["name"]} (@{t["handle"]})')
            try:
                tweets = fetch_target(driver, t)
                print(f'[twitter-collector]   → {len(tweets)} 条 (30/24h 窗口)')
                results.append({'target': t, 'tweets': tweets, 'error': None})
                challenge_streak = 0
            except LoginWallError:
                login_wall = True
                print('[twitter-collector] ❌ 登录态失效', file=sys.stderr)
                break
            except ChallengeError as e:
                # CL012: 不因连续挑战提前终止 —— 旧行为会让「2 个账号被挡」直接丢掉其余 8 个账号，
                # 再叠加覆盖式写盘 = 数据腰斩。这里改为跳过 + 递进退避（防风控升级但仍取完余下 target）。
                challenge_streak += 1
                print(f'[twitter-collector] ⚠️  {e}, 跳过该账号', file=sys.stderr)
                results.append({'target': t, 'tweets': [], 'error': str(e)})
                backoff = min(CHALLENGE_BACKOFF_CAP, CHALLENGE_BACKOFF_SEC * challenge_streak)
                if challenge_streak >= 2:
                    print(f'[twitter-collector] ⚠️  连续 {challenge_streak} 账号遇验证挑战, '
                          f'退避 {backoff:.0f}s 后继续 (不丢余下账号)', file=sys.stderr)
                time.sleep(backoff)
            except Exception as e:
                challenge_streak = 0
                print(f'[twitter-collector] ⚠️  抓取失败: {e}', file=sys.stderr)
                results.append({'target': t, 'tweets': [], 'error': str(e)})

        write, last_error, code = evaluate_results(results, login_wall=login_wall)
        if code == 2:
            print(f'[twitter-collector] ❌ {LOGIN_HINT}', file=sys.stderr)
            return 2
        if not write:
            fails = [f'{r["target"].get("name")}: {r.get("error") or "无 30/24h 窗口内推文"}'
                     for r in results if r.get('error')]
            reason = '; '.join(fails) if fails else '全部 target 均无 30/24h 窗口内推文'
            print(f'[twitter-collector] ❌ 本轮无可用数据, 不写盘 '
                  f'(保留上次 twitter.json): {reason}', file=sys.stderr)
            return 1

        ok_results = [r for r in results if r.get('tweets')]
        docs = [target_doc(r['target'], r['tweets']) for r in ok_results]
        total = sum(len(r['tweets']) for r in ok_results)
        doc = build_document(docs, last_error=last_error)
        doc = merge_document(doc, _load_previous_document())
        total = sum(len(t.get('tweets') or []) for t in doc.get('targets') or [])
        write_document(doc)
        print(f'[twitter-collector] ✅ 写盘 data/twitter.json ({total} 条推文)')
        if doc.get('stale_targets'):
            print('[twitter-collector] ♻️  本轮未取到，保留上轮数据: '
                  + ', '.join(doc['stale_targets']))
        if last_error:
            print(f'[twitter-collector] ⚠️  last_error: {last_error}')
        commit_and_push(total)
        return 0
    finally:
        try:
            if driver:
                driver.quit()
        except Exception:
            pass
        lock.release()


# ===== CLI (RIG-2) =====

def parse_args(argv):
    """CLI 解析: 默认 collect; 未知参数/多余参数 → 打印用法并 SystemExit(1)。"""
    if not argv:
        return {'mode': 'collect'}
    arg = argv[0]
    if arg in ('-h', '--help'):
        print(USAGE)
        raise SystemExit(0)
    if arg == '--collect':
        mode = 'collect'
    elif arg == '--login':
        mode = 'login'
    elif arg == '--dry-run':
        mode = 'dry-run'
    elif arg == '--attach':
        mode = 'attach'
    else:
        print(USAGE, file=sys.stderr)
        raise SystemExit(1)
    if len(argv) > 1:
        print(USAGE, file=sys.stderr)
        raise SystemExit(1)
    return {'mode': mode}


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    try:
        args = parse_args(argv)
    except SystemExit as e:
        return e.code if e.code is not None else 0

    profile_dir = Path(os.environ.get('TWITTER_PROFILE_DIR') or DEFAULT_PROFILE_DIR)
    mode = args['mode']

    if mode == 'login':
        return cmd_login(profile_dir)

    try:
        targets = load_config()
    except ConfigError as e:
        print(f'[twitter-collector] ❌ 配置错误: {e} (exit 1)', file=sys.stderr)
        return 1

    enabled = [t for t in targets if t['enabled']]
    if mode == 'dry-run':
        if not enabled:
            print('[twitter-collector] ❌ 无启用目标 (data/twitter-targets.yaml)',
                  file=sys.stderr)
            return 1
        return cmd_dry_run(enabled, profile_dir)

    if not enabled:
        # O-12: 空 targets/全 disabled → 写空文件 exit 0 + 提示
        write_document(build_document([]))
        print('[twitter-collector] ⚠️  data/twitter-targets.yaml 无启用目标, '
              '已写空 data/twitter.json')
        commit_and_push(0)
        return 0

    # FlClash 代理（X 需要）: 按需拉起（CL151）; 就绪失败 ⇒ 本轮跳过（不计失败/不通知/exit 0）
    if not _ensure_proxy_ready():
        print('[twitter-collector] ⏸️  跳过本轮: FlClash 代理未就绪'
              ' (非异常, 不计失败; 见 daily-checker CL151)', file=sys.stderr)
        return 0

    cdp_port = None
    if mode == 'attach':
        cdp_port = _env_port('TWITTER_CDP_PORT', 9222)
        print(f'[twitter-collector] attach 模式: CDP 127.0.0.1:{cdp_port}')
    rc = cmd_collect(enabled, profile_dir, cdp_port=cdp_port)
    if rc == 2:      # 登录墙: stderr 已有提示, 再补一条本地异常通知 (best-effort, 不影响退出码)
        _notify_login_required()
    return rc


if __name__ == '__main__':
    # 唯一捕获点 (§11.1-1)：文案/退出码同源 cli_interrupt（§11.2），禁手抄第二份
    from cli_interrupt import emit  # 入口段内 import ⇒ 被 importlib 加载时零副作用

    try:
        sys.exit(main())
    except KeyboardInterrupt:
        emit('python3 scripts/twitter-collector.py', sys.argv)
