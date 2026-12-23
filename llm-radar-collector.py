#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Karpathy Principles - AI编程四大原则
=====================================
1. 先思考 - 不假设，不隐藏困惑 → 不确定就问，多种解释列出
2. 保持简单 - 最小代码解决问题 → 无多余抽象
3. 精准修改 - 只改必须改的 → 不"顺便"改进邻接代码
4. 目标驱动 - 测试先行，验证闭环 → "修bug"→"写测试复现→让测试通过"

Version: 1.0(2026-06-11)
契约: login-check-contract v1.0（`chrome --status` 的 provider/logged/kind/evidence/checked_at + rc 0/2）
Description
- LLM Radar 数据采集脚本
- 抓取 LLM 行业新闻 → LLM 提取实体 → 合并到 snapshot.json
- 通过 llm-manager 统一调用大模型，支持自动故障切换

Environments:
- Python >= 3.11

Dependency
- openai >= 1.0.0（DeepSeek API 调用）
- requests >= 2.31.0（新闻源抓取）
- beautifulsoup4 >= 4.12.0（HTML 解析）
"""

import sys

# 「x.com 可达性门」依赖真源里的两个函数; 先置 None 再在 import 块里覆盖 ——
# import 块走 KeyboardInterrupt 分支时静态检查会判「可能未绑定」, 显式占位可消掉该噪音。
_flclash_probe_best = None
_flclash_ensure_for_url = None
_flclash_retry_timeout = 0.0

# §11.1-2 「护栏必须覆盖模块级 import」: 本文件既是入口又是库（3284 行, 无法把 import 搬进
# __main__ 段），故 import 块自带 try；被 importlib 当库加载（tests/conftest.py）时**必须重抛**。
try:
    import os
    import re
    import json
    import time
    import shutil
    import subprocess
    import platform
    import socket
    import html
    import unicodedata
    from pathlib import Path
    from datetime import datetime, timedelta, timezone
    # 重依赖惰性化 (§11.1-2, cli-args-reference): openai / prettytable 改到调用处 import
    # ⇒ Ctrl-C 落在 import 期时也走 __main__ 守卫（cli_interrupt），不再吐裸栈。
    # FlClash 探测唯一真源 = scripts/flclash_proxy.py
    # 本文件在仓根, helper 在 scripts/ ⇒ 显式注入 scripts 路径 (勿在此重写 pgrep/osascript 逻辑)。
    sys.path.insert(0, str(Path(__file__).resolve().parent / 'scripts'))
    from flclash_proxy import (  # noqa: E402  (须在 sys.path 注入之后)
        ensure_ready as _flclash_ensure_ready,
        ensure_for_url as _flclash_ensure_for_url,
        is_running as _flclash_is_running,
        probe_best as _flclash_probe_best,
        REACH_RETRY_TIMEOUT as _flclash_retry_timeout,
        release as _flclash_release,
    )
except KeyboardInterrupt:
    if __name__ != '__main__':
        raise
    # 入口期中断: 用最小依赖自举（此时 cli_interrupt 尚未导入），文案仍走单一真源
    import os.path
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'scripts'))
    from cli_interrupt import emit
    emit('lr', sys.argv)


def _env_int(name, default, lo=None):
    """env 整数安全解析（CL151 §3 坑位: 空串/非数字/越界不得在 import 期 traceback 打死进程）。"""
    try:
        n = int(str(os.environ.get(name, '') or default).strip())
    except (TypeError, ValueError):
        return default
    return default if (lo is not None and n < lo) else n


def _env_float(name, default, gt=None, ge=None):
    """env 浮点安全解析（与 `_env_int` 同口径; 2026-10-26 review 补齐 float 类未收口项）。

    gt: 必须**严格大于**该值（超时/小时数这类量 0 与负数都无意义 → 回退默认）。
    ge: 必须**大于等于**该值（2026-11-09 新增：容差这类量允许 0，但不允许负数）。
    """
    try:
        n = float(str(os.environ.get(name, '') or default).strip())
    except (TypeError, ValueError):
        return default
    if gt is not None and n <= gt:
        return default
    if ge is not None and n < ge:
        return default
    return n


def _cfg_get(key, default):
    """读配置真源 `config/llm-radar.yaml`（env 覆盖优先）；不可用 ⇒ 默认（2026-12-16）。"""
    try:
        import lr_config as _c                                      # noqa: PLC0415
        return _c.get(key, default)
    except Exception:                                              # noqa: BLE001
        return default


def _cfg_num(key, default, gt=None):
    """数值型配置的安全读取（非法值回退默认，与 `_env_*` 同口径）。"""
    try:
        n = float(_cfg_get(key, default))
    except (TypeError, ValueError):
        return default
    if gt is not None and n <= gt:
        return default
    return n


# 本地代理端口（Mac FlClash / 云主机 mihomo 同为 7890；CL037）。
# Linux 无系统代理 ⇒ Chrome 不会自动走 7890，须显式 --proxy-server；只在端口在听时才加，
# 避免 Mac 上 FlClash 未启动时把 Chrome 指向死端口。
LOCAL_PROXY_HOST = '127.0.0.1'
LOCAL_PROXY_PORT = 7890


def _local_proxy_server_arg(host=LOCAL_PROXY_HOST, port=LOCAL_PROXY_PORT, timeout=0.3):
    """本机 7890 在听 ⇒ 返回 '--proxy-server=http://127.0.0.1:7890'；否则 None（探测失败不抛）。"""
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return f'--proxy-server=http://{host}:{port}'
    except OSError:
        return None


# 海外源就绪等待 (对齐声明层真源 macosx-service-policy.json: verify.wait=180s / ports=[7890])
FLCLASH_READY_TIMEOUT = _env_float('LLM_RADAR_FLCLASH_READY_TIMEOUT', 180.0, gt=0)


# 源降级: 连续失败 ≥ DEGRADED_FAILS → 本轮跳过; 但距上次真实尝试超过 DEGRADED_RETRY_HOURS 会放行重试一次。
# (2026-10-09 实锤: 一次 chromedriver 环境故障让 qbitai 累计 18 次并被永久判「已降级」, 永不重试)
DEGRADED_FAILS = _env_int('LLM_RADAR_DEGRADED_FAILS', 3, lo=1)
DEGRADED_RETRY_HOURS = _env_float('LLM_RADAR_DEGRADED_RETRY_HOURS', 6.0, gt=0)
# 采集最短间隔 + 容差（2026-11-09）：cron 在整点 :40 触发，上次成功常在 :4x ⇒ 严格 6h 判据会
# 稳定跳过（实测 5.97h），节拍被拖到 7h。容差把「差几分钟」按到点处理，避免系统性少采。
COLLECT_MIN_INTERVAL_HOURS = _cfg_num('collect.interval_hours', 6.0, gt=0)   # 真源 config/llm-radar.yaml
COLLECT_INTERVAL_TOLERANCE_MIN = _env_float('LLM_RADAR_INTERVAL_TOLERANCE_MIN', 10.0, ge=0)


def _is_flclash_running():
    """FlClash 代理是否运行（macOS）。

    非 macOS 恒 True（跳过检测）; 探测异常 → False。
    口径真源: scripts/flclash_proxy.py（精确名 ∪ 应用路径双判据）。
    """
    return _flclash_is_running()


def _ensure_flclash_ready(timeout=FLCLASH_READY_TIMEOUT):
    """确保 FlClash 就绪（未运行 → 拉起 + 等端口 LISTEN）; 真源 = scripts/flclash_proxy.py。"""
    try:
        return bool(_flclash_ensure_ready(timeout=timeout).get('ok'))
    except Exception as e:
        print(f'{datetime.now().strftime("%Y-%m-%d %H:%M:%S")} ⚠️  FlClash 启动异常: {e}')
        return False


def _release_flclash():
    """释放 FlClash（真源; 未运行时空操作, 幂等）。"""
    try:
        return bool(_flclash_release().get('ok'))
    except Exception as e:
        print(f'{datetime.now().strftime("%Y-%m-%d %H:%M:%S")} ⚠️  FlClash 释放异常: {e}')
        return False

# ===== Constants =====
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / 'data'
CACHE_DIR = PROJECT_ROOT / 'cache'
SNAPSHOT_PATH = DATA_DIR / 'snapshot.json'
# 运行时产物按 cli-runtime-files v1.0 规范进 cache/ (gitignored); data/ 只留真实数据
FETCH_CACHE_PATH = CACHE_DIR / 'llm-radar-collector' / 'fetch-cache.json'

# auto-push 允许提交的路径 = 采集器自己写的数据产物（2026-10-09 收窄）。
# 原实现 `git add -A` 会把工作树里任何未提交改动一起卷进数据 commit —— 实测 351f020 把
# llm-radar-collector.py(239 行) + 新增测试(240 行) 卷进 `update data (43 changes)`；
# 远端 clone 的本地改动（如 .cli-registry.yaml 机器值）同样会被卷走。manual `lr commit` 仍按人工意图走 -A。
AUTO_PUSH_PATHS = ('timestamp.json', 'overview.json', 'data/snapshot.json')


def _auto_push_paths(root=None):
    """auto-push 本轮要提交的现存数据产物路径（缺文件的自动跳过, 避免 pathspec 报错）。"""
    base = root or PROJECT_ROOT
    return [rel for rel in AUTO_PUSH_PATHS if (base / rel).exists()]
COLLECTOR_LOG = CACHE_DIR / 'logs' / 'llm-radar-collector' / 'collector.log'
SKILLS_DIR = PROJECT_ROOT / 'skills'

# ===== Status 阈值 (lr status checkpoint 协议) =====
# STALE_HOURS 对齐 scripts/llm-radar-health.py 语义 (12h, 2026-09-03 从 7h 放宽:
# 正常 cron 7h 节奏 + 跨夜空窗 10-14h 需余量, 避免跨夜必报误触发 heal);
# CRITICAL_HOURS 独立常量 (48, 非 STALE*7 近似)
STALE_HOURS = _cfg_num('alert.stale_hours', 12.0)            # warning 阈值（真源 config/llm-radar.yaml）
CRITICAL_HOURS = _env_int('LLM_RADAR_CRITICAL_HOURS', 48, lo=1)  # critical 阈值
# 单个新闻源抓取超时（Selenium page load / 显式等待 / requests 共用；2026-12-16 由 25/25/15 统一为 30）
FETCH_TIMEOUT_S = int(_cfg_num('collect.fetch_timeout_s', 30, gt=0))
# status 的处置出口文案（daily-checker 转交 2026-12-23 / DAILY-CHECKER-CL484）:
# warning/critical 的 message 尾部带「 · 处置: <cmd>」, 与 actions[] 的 run/repair 命令同源
STATUS_RUN_CMD = 'lr run --force'

# ===== Status 陈旧度「判定点」口径 (crossrepo-llm-radar-staleness / DAILY-CHECKER-CL191) =====
# 问题: 夜间 22:00–08:00 用户合盖、采集不可能跑 ⇒ 纯绝对小时数必然在早晨误报
#       (2026-10-27 07:42 报「昨日 19:33 采到, 12.2h 前」)。
# 口径: 当日首次成功采集 + 宽限之前**不评陈旧**; 当天还没首采则以「当日应到时刻 + 宽限」为判定点。
#       >CRITICAL_HOURS 例外 —— 超过 48h 无论几点都判 critical (不当安静)。
FIRST_SLOT_TODAY = (os.environ.get('LLM_RADAR_FIRST_SLOT') or '09:40').strip() or '09:40'
STALENESS_GRACE_MIN = _env_int('LLM_RADAR_STALENESS_GRACE_MIN', 30, lo=0)


def _parse_hhmm(value):
    """'09:40' → (9, 40)；非法/越界 → None。"""
    try:
        hh, mm = str(value).split(':')
        h, m = int(hh), int(mm)
    except (AttributeError, ValueError):
        return None
    return (h, m) if (0 <= h <= 23 and 0 <= m <= 59) else None


def first_success_today(now, metrics, ts_data=None):
    """当天（本地时区）首条成功采集时刻；没有则 None。

    真源 = data/metrics.json 的 run_history（每次 run 追加, 保留 30 条）；
    回退 = timestamp.json 的 last_run_at（须 status=success 且落在今天）。
    """
    today = now.date()
    best = None
    for item in (metrics or {}).get('run_history') or []:
        if not isinstance(item, dict) or not item.get('success'):
            continue
        try:
            dt = datetime.fromisoformat(str(item.get('time') or ''))
        except (TypeError, ValueError):
            continue
        if dt.date() == today and (best is None or dt < best):
            best = dt
    if best is None and isinstance(ts_data, dict) and ts_data.get('last_run_status') == 'success':
        try:
            dt = datetime.fromisoformat(str(ts_data.get('last_run_at') or ''))
        except (TypeError, ValueError):
            dt = None
        if dt is not None and dt.date() == today:
            best = dt
    return best


def staleness_judge_point(now, first_ok=None):
    """陈旧度判定点：已首采 ⇒ 首采+宽限；未首采 ⇒ 当日应到时刻+宽限。"""
    if first_ok is not None:
        return first_ok + timedelta(minutes=STALENESS_GRACE_MIN)
    hh, mm = _parse_hhmm(FIRST_SLOT_TODAY) or (9, 40)
    expect = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
    return expect + timedelta(minutes=STALENESS_GRACE_MIN)


def staleness_verdict(now, last_dt, first_ok=None):
    """→ (freshness, judged, judge_at)。judged=False ⇒ 陈旧度不生效, freshness 恒 'ok'。"""
    judge_at = staleness_judge_point(now, first_ok)
    if last_dt is None:
        return 'critical', True, judge_at
    age_hours = max(0.0, (now - last_dt).total_seconds() / 3600)   # 未来时间戳(时钟偏移)当 0 处理
    if age_hours > CRITICAL_HOURS:
        return 'critical', True, judge_at          # >48h 一律判, 不受判定点保护
    if now < judge_at:
        return 'ok', False, judge_at               # 未到判定点
    if age_hours > STALE_HOURS:
        return 'warning', True, judge_at
    return 'ok', True, judge_at

# ===== News Sources =====
SOURCES = {
    'qbitai': {
        'name': '量子位',
        'url': 'https://www.qbitai.com',
        'category': '中文媒体',
        'search_queries': ['大模型', 'LLM', 'AI融资', 'AI发布'],
    },
    'jiqizhixin': {
        'name': '机器之心',
        'url': 'https://www.jiqizhixin.com',
        'category': '中文媒体',
        'search_queries': ['大模型', 'AI', 'LLM', '深度学习'],
    },
    'infoq': {
        'name': 'InfoQ',
        'url': 'https://www.infoq.cn/topic/AI',
        'category': '中文技术媒体',
        'search_queries': ['大模型', 'AI', 'LLM', 'AI 工程化'],
    },
    '36kr': {
        'name': '36氪',
        'url': 'https://36kr.com/search/articles/大模型',
        'category': '中文科技媒体',
        'search_queries': ['大模型', 'AI融资', 'LLM'],
    },
    # techcrunch REMOVED - Selenium page load timeout
    'github-trending': {
        'name': 'GitHub Trending',
        'url': 'https://github.com/trending?since=weekly',
        'category': '开发者',
        'search_queries': ['llm', 'ai', 'gpt', 'transformer'],
    },
    'huggingface': {
        'name': 'HuggingFace Papers',
        'url': 'https://huggingface.co/papers',
        'category': '研究',
        'search_queries': ['llm', 'language model', 'reasoning'],
    },
}

# 维度中文名
DIM_LABELS = {
    'providers': '厂商',
    'people': '人物',
    'tools': '工具',
    'llms': '大模型',
    'hotspots': '热点',
}

# Selenium 无头抓取配置：每源定义 CSS 选择器（title_sel → 标题, link_sel → 链接, date_sel → 日期）
# 选择器取不到时 fallback 到通用智能链接检测（找页面上所有有效链接）
SCRAPERS = {
    'qbitai': {
        # 2026-10-09 改版: 标题从 h2 a 迁到 .picture_text 内 h4 a（文章 URL 也从 /archives/<id> 变 /YYYY/MM/<id>.html）
        # 旧 wait_sel='h2 a' 会静默等满 25s 超时 → 每次抓取都失败（qbitai 累计 18 次降级的一半原因）
        'wait_sel': '.picture_text, .article_list, body',
        'title_sel': 'h4 a',
        'link_sel': 'h4 a',
        'date_sel': '.time, .entry-date, time, .date',
        'link_filter': lambda h: 'qbitai.com' in h,
    },
    'jiqizhixin': {
        'wait_sel': 'body',
        'title_sel': 'a.title, h3 a, h2 a',
        'link_sel': 'a.title, h3 a, h2 a',
        'date_sel': 'time, .date, .time',
        'scroll': True,
    },
    'infoq': {
        'wait_sel': 'body',
        'title_sel': 'a[href*="/article/"], h3 a, h4 a',
        'link_sel': 'a[href*="/article/"], h3 a, h4 a',
        'date_sel': 'time, .date, span.date',
        'scroll': True,
    },
    # techcrunch REMOVED
    '36kr': {
        'wait_sel': 'body',
        'title_sel': 'a[href*="/article/"], h3 a, .title a',
        'link_sel': 'a[href*="/article/"], h3 a, .title a',
    },
    'github-trending': {
        'wait_sel': 'article.Box-row',
        'title_sel': 'h2.h3 a, article.Box-row h2 a',
        'link_sel': 'h2.h3 a, article.Box-row h2 a',
        'date_sel': 'relative-time',
    },
    'huggingface': {
        'wait_sel': 'body',
        'title_sel': 'a[href*="/papers/"], h3 a, article h3 a',
        'link_sel': 'a[href*="/papers/"], h3 a, article h3 a',
        'date_sel': 'time, .date',
        'scroll': True,
    },
}


class LLMRadarCollector:
    """LLM Radar 数据采集器"""

    # 已知别名映射：变体名 → 主条目 id
    KNOWN_ALIASES = {
        'z.ai': 'zhipu-ai',
        'z.AI(智谱)': 'zhipu-ai',
        '阿里巴巴': 'alibaba',
        '阿里云': 'alibaba',
        '阿里千问': 'alibaba',
        '微信': 'tencent',
        '腾讯微信': 'tencent',
    }

    # 规范化时去掉的常见后缀
    NORMALIZE_SUFFIXES = ['科技', '云', 'AI', '大模型', '千问', '研究院', '实验室']

    def __init__(self):
        self.project_root = PROJECT_ROOT
        self.data_dir = DATA_DIR
        self.snapshot_path = SNAPSHOT_PATH
        self.fetch_cache_path = FETCH_CACHE_PATH
        self.api_key = self._load_api_key()
        self.base_url = "https://api.deepseek.com/v1"
        self._quality_detail = ''
        self._quality_warnings = []
        self.fetch_skipped = {}       # 本轮被跳过的源: key → 'degraded' / 'no_flclash'（跳过 ≠ 失败）
        self._flclash_owned = False   # 本轮由本采集器拉起的 FlClash（仅此情形采集后释放）
        # 本轮失败的结构化留痕: {'kind','at','detail'}；run() 开头清空，_observe 落 metrics。
        # 目的: 401 / 400 model / 超时 / 解析失败不再坍缩成同一个 consecutive_fails 标量。
        self._last_error = None
        # CL021: 本轮结局 'ok'|'skip'|'fail'|'driver_blocked'，供 main() 映射 rc（方案 §7.5）
        self._run_outcome = None
        # CL021: _driver_gate() 结果缓存 —— P1(run) / P2(fetch_all) 同轮只探测一次（约 0.66s）
        self._driver_gate_result = None

    def _load_api_key(self):
        """从环境变量加载 DeepSeek API key"""
        key = os.environ.get('DEEPSEEK_API_KEY', '')
        if key:
            self._print_ok('DeepSeek API key 已从环境变量加载')
        else:
            self._print_err('DEEPSEEK_API_KEY 未配置，请在 .env 文件或环境变量中设置')
        return key

    # ===== 失败分类留痕（S1）=====
    # 只回答「哪一类外部依赖失效」，不做重试/降级决策（重试策略仍由各调用点负责）。
    # CL021: `driver_version_mismatch` = Chrome 与 chromedriver 主版本不一致（环境类故障, 由 _driver_gate 判定）。
    _ERR_KINDS = ('auth', 'auth_missing', 'model', 'quota', 'network', 'parse', 'empty',
                  'fetch', 'merge', 'driver_version_mismatch', 'other')

    @staticmethod
    def _classify_llm_error(exc):
        """把 LLM 调用异常归到稳定类别（供 metrics / status 消费，勿在文案里塞异常原文）。"""
        code = getattr(exc, 'status_code', None)
        s = str(exc).lower()
        if code in (401, 403) or 'authentication' in s or 'invalid api key' in s:
            return 'auth'
        if (code == 400 and 'model' in s) or 'model_not_found' in s or 'does not exist' in s:
            return 'model'
        if code in (402, 429) or 'insufficient balance' in s or 'rate limit' in s or 'quota' in s:
            return 'quota'
        if any(k in s for k in ('timeout', 'timed out', 'connection', 'connect error',
                                'ssl', 'proxy', 'temporary failure', 'name or service')):
            return 'network'
        return 'other'

    def _note_error(self, kind, detail=''):
        """记录本轮失败类别（kind 必须在 _ERR_KINDS 内；detail 截断 + 脱敏后落 metrics）。"""
        kind = kind if kind in self._ERR_KINDS else 'other'
        text = str(detail or '')
        if self.api_key:
            text = text.replace(self.api_key, 'sk-***')
        self._last_error = {
            'kind': kind,
            'at': self._ts(),
            'detail': text.replace('\n', ' ')[:120],
        }
        return self._last_error

    def _ts(self):
        """返回当前时间戳字符串，用于日志前缀"""
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

    @staticmethod
    def _log_stream():
        """日志流: `--json` 模式下 stdout 只许放信封 ⇒ 人类可读行一律走 stderr（§7 / §11.1-3）。

        2026-11-09 实测: 未分流时 `lr fetch qbitai --json` 的 stdout = 124B（env banner 66B + 信封 58B），
        按 stdout 解析 JSON 的消费方（1A / cron / hm check）会直接解析失败。
        """
        return sys.stderr if '--json' in sys.argv else sys.stdout

    def _print_ok(self, msg):
        print(f'{self._ts()} ✅ {msg}', file=self._log_stream())

    def _print_err(self, msg):
        print(f'{self._ts()} ❌ {msg}', file=self._log_stream())

    def _print_info(self, msg):
        print(f'{self._ts()} ℹ️  {msg}', file=self._log_stream())

    def _print_warn(self, msg):
        print(f'{self._ts()} ⚠️  {msg}', file=self._log_stream())

    def _call_deepseek(self, system_content, user_content, model="deepseek-chat", max_tokens=8192):
        """调用 DeepSeek API

        2026-08-10: 默认模型从 deepseek-v4-flash 改为 deepseek-chat —
        v4-flash 对长 prompt(完整 schema + 新闻)稳定返回空 content(finish=length 计满 token),
        deepseek-chat 同输入稳定输出完整 JSON(实测 12000 字符输入 + 5 类实体全解析)。
        """
        if not self.api_key:
            self._print_err('API key 未配置')
            self._note_error('auth_missing', 'DEEPSEEK_API_KEY 未配置')
            return None
        try:
            from openai import OpenAI  # §11.1-2 惰性 import（0.4s 级重依赖，勿回模块级）
            client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_content},
                    {"role": "user", "content": user_content},
                ],
                max_tokens=max_tokens,
                temperature=0.1,
            )
            msg = resp.choices[0].message
            return {"content": msg.content, "prompt_tokens": resp.usage.prompt_tokens, "completion_tokens": resp.usage.completion_tokens} if resp.usage else {"content": msg.content}
        except Exception as e:
            self._print_err(f'DeepSeek API 调用失败: {e}')
            self._note_error(self._classify_llm_error(e), f'{type(e).__name__}: {e}')
            return None

    # ===== Git 同步与推送 =====
    # 所有 git 操作均用 subprocess.run(['git', ...]) list-form，禁止 shell=True。
    # D1 数据白名单（CL006 v1.1-r2）：语义收敛仅自动处理这些由采集器生成的 tracked 数据文件；
    # 白名单外冲突（源码/文档/配置，含 data/twitter-targets.yaml，O-4）→ abort 人工，绝不自动解决。
    _CONVERGE_WHITELIST = ('data/snapshot.json', 'overview.json', 'timestamp.json', 'data/twitter.json')
    _CONVERGE_MSG = 'merge@llm-radar: auto-converge dual-writer data (semantic union)'
    # 时间字段优先级：存在即用、不交叉比较（RIG-9）；updated_at 仅作无语义日期字段的 fallback
    _TIME_FIELDS = ('last_event_date', 'date', 'updated_at')

    def _git_run(self, *args, timeout=60):
        """统一 git 子进程封装。返回 CompletedProcess，不抛异常。"""
        try:
            return subprocess.run(['git', *args], cwd=self.project_root,
                                  capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(['git', *args], 124, '', 'git timeout')
        except OSError as e:
            return subprocess.CompletedProcess(['git', *args], 125, '', str(e))

    def _has_rebase_state(self):
        """检测 .git 是否残留 rebase 状态（rebase-merge / rebase-apply）"""
        git_dir = self.project_root / '.git'
        if not git_dir.exists():
            return False
        return (git_dir / 'rebase-merge').exists() or (git_dir / 'rebase-apply').exists()

    def _abort_rebase(self):
        """清理残留 rebase 状态（自愈 7/14 与 8/12 现场）"""
        if self._has_rebase_state():
            self._print_warn('检测到残留 rebase 状态，执行 git rebase --abort 清理')
            self._git_run('rebase', '--abort')

    def _sync_remote(self):
        """pre-run 同步：fetch + merge --ff-only；分叉时先自动收敛（_converge_fork，
        语义并集 merge commit + push），收敛失败才回退本地优先。先清理残留 rebase。

        仅落后时 ff 由本方法完成；本地新采集数据仍由 _auto_push 统一 commit + push
        （分叉收敛产生的 merge commit 除外）。所有 git 失败仅 warning，不阻断采集。
        """
        try:
            self._abort_rebase()

            r = self._git_run('fetch', 'origin', 'main', timeout=90)
            if r.returncode != 0:
                self._print_warn(f'远端同步失败，跳过，本地优先: {(r.stderr or "").strip()[:100]}')
                return

            r = self._git_run('merge-base', '--is-ancestor', 'HEAD', 'origin/main')
            if r.returncode == 0:
                # 本地落后且可快进 → fast-forward
                m = self._git_run('merge', '--ff-only', 'origin/main')
                if m.returncode == 0:
                    self._print_ok('remote 已同步（fast-forward）')
                else:
                    self._print_warn(f'fast-forward 合并失败，跳过: {(m.stderr or "").strip()[:100]}')
            else:
                # HEAD 不在 origin/main 里, 有两种完全不同的情况, 不能都当分叉:
                #   a) origin/main 是 HEAD 的祖先 ⇒ **仅本地领先**（上次 push 未完成/主动攒批）,
                #      属正常中间态, 交给 _auto_push; 收敛在这里只会做一次空 merge 然后报
                #      「收敛 merge commit 失败: 」(无 stderr) 的假告警。
                #   b) 双向各有提交 ⇒ 真分叉, 才走语义并集收敛。
                ahead_only = self._git_run('merge-base', '--is-ancestor', 'origin/main', 'HEAD')
                if ahead_only.returncode == 0:
                    n = (self._git_run('rev-list', '--count', 'origin/main..HEAD').stdout or '').strip()
                    self._print_info(f'本地领先 origin/main {n or "?"} 笔（待 auto-push 推送，非分叉）')
                else:
                    self._print_warn('远端分叉，尝试自动收敛...')
                    if not self._converge_fork():
                        self._print_warn('收敛失败，本地优先（下轮 run/push 再试）')
        except Exception as e:
            self._print_warn(f'远端同步异常，跳过: {e}')

    def _clean_conflict_file(self, path):
        """写盘前清理冲突标记污染的文件。

        tracked → git checkout --theirs（取远端为基）；untracked → os.remove。
        任何清理失败仅 warning，调用方随后用新内容覆盖写入。
        """
        markers = ('<<<<<<< HEAD', '=======', '>>>>>>>')
        try:
            if not path.exists():
                return
            if not any(m in path.read_text(encoding='utf-8', errors='replace') for m in markers):
                return
        except Exception:
            return

        self._print_warn(f'检测到冲突标记，清理文件: {path.name}')
        try:
            rel = str(path.resolve().relative_to(self.project_root.resolve()))
        except ValueError:
            rel = str(path)
        r = self._git_run('ls-files', '--error-unmatch', rel)
        if r.returncode == 0:
            # git 已跟踪 → 取远端版本为基（本地 run 的合并结果随后完整覆盖）
            c = self._git_run('checkout', '--theirs', '--', rel)
            if c.returncode != 0:
                self._print_warn(f'checkout --theirs 失败: {(c.stderr or "").strip()[:100]}')
        else:
            # untracked（首次创建 / gitignored）→ 直接删除，由本次写入全新内容
            try:
                os.remove(path)
            except OSError as e:
                self._print_warn(f'删除冲突文件失败: {e}')

    def _write_dead_letter(self, changelog, error):
        """推送失败数据存档（保留最近 10 次），不抛异常。"""
        dead_path = self.data_dir / 'dead-letter.json'
        try:
            dead = json.loads(dead_path.read_text()) if dead_path.exists() else []
            dead.append({
                'time': datetime.now().isoformat(),
                'changelog_count': len(changelog),
                'error': error[:500],
                'changelog_snapshot': changelog[:20],  # 最多保留 20 条避免失控
            })
            dead = dead[-10:]  # 保留最近 10 次
            dead_path.write_text(json.dumps(dead, ensure_ascii=False, indent=2))
            self._print_info('推送失败数据已存档到 dead-letter.json')
        except Exception as dl_err:
            self._print_warn(f'dead letter 写入失败: {dl_err}')

    def _push_ahead_on_skip(self):
        """采集被 6h 防抖跳过时, 单独把「本地已提交未推送」的 commit 推上去。

        动机(2026-11-06 实测): auto-push 挂在 run() 的采集尾巴上, 采集被防抖跳过 ⇒
        手工/半自动产生的 commit 会被压在本地最多 6h, 期间 `lr status` 恒「待推」。
        这里只推**已提交**的内容: 不产数据、不动工作区; 落后/真分叉不在这里处理
        （交给下一轮采集的 _sync_remote / _converge_fork）。
        返回 True 表示尝试过推送。
        """
        if getattr(self, '_skip_push', False):
            return False
        ahead, behind, state = self._git_divergence()
        if state != 'pending_push' or not ahead:
            return False
        subjects = (self._git_run('log', '--oneline', '-3', 'origin/main..HEAD').stdout or '').strip()
        self._print_info(f'采集被跳过, 但本地有 {ahead} 笔待推提交 → 单独推送')
        for line in subjects.splitlines()[:3]:
            self._print_info(f'  · {line[:100]}')
        self._push_with_recovery([], f'采集跳过通道: 推送本地待推 {ahead} 笔')
        return True

    def _push_with_recovery(self, changelog, msg):
        """push 冲突自愈：push rejected → pull --rebase 重试（成功即普通 push，无 force）
        → rebase 冲突走 _converge_fork 语义并集收敛 → 仍失败 dead-letter + 人工提示。

        结束始终清理残留 rebase/merge 状态；任何失败不抛异常。
        """
        try:
            r = self._git_run('push', 'origin', 'main', timeout=120)
            if r.returncode == 0:
                self._print_ok(f'auto-push 完成: {msg}')
                return

            stderr = (r.stderr or '').strip()
            self._print_warn(f'push rejected，尝试收敛: {stderr[:150]}')

            # 尝试 1: pull --rebase（远端有新增；成功后本地已含远端 → 普通 push 即 ff）
            r = self._git_run('pull', '--rebase', 'origin', 'main', timeout=120)
            if r.returncode == 0:
                p = self._git_run('push', 'origin', 'main', timeout=120)
                if p.returncode == 0:
                    self._print_ok('auto-push 完成（rebase 后推送）')
                    return
                self._print_warn(f'rebase 后 push 失败: {(p.stderr or "").strip()[:150]}')
            else:
                self._print_warn(f'pull --rebase 失败/冲突: {(r.stderr or "").strip()[:150]}')
                self._abort_rebase()
                # CL006 v1.1-r2: rebase 冲突 = 双向数据分叉 → 语义并集自动收敛。
                # 无 force push：不覆盖任一端数据由并集保证（v1.4 防覆盖意图保留并强化）。
                if self._converge_fork():
                    p = self._git_run('push', 'origin', 'main', timeout=120)
                    if p.returncode == 0:
                        self._print_ok('auto-push 完成（语义收敛后推送）')
                        return
                    self._print_warn(f'语义收敛后 push 失败: {(p.stderr or "").strip()[:150]}')
                self._print_err('rebase 冲突且收敛失败: 数据已存档 dead-letter, 需人工 merge')
                self._write_dead_letter(changelog,
                                        'rebase 冲突 (双向分叉): 语义收敛失败, 人工 merge 后重试')
                return

            # 仍失败 → dead-letter（不抛异常）
            self._write_dead_letter(changelog, stderr)
        finally:
            self._abort_rebase()

    # ===== 语义并集（D1, CL006 v1.1-r2）=====
    # 跨机确定性：_merge_semantic 与 _union_by_id 对称（参数交换结果一致），
    # tie-break 取字典序较大值，不依赖执行机/merge 方向。

    @staticmethod
    def _is_empty(v):
        """空值判定：None / 空串 / 空容器。"""
        return v is None or v == '' or v == [] or v == {}

    @classmethod
    def _lex_key(cls, v):
        """JSON 规范化比较键（字符串按 Unicode 码点；数字先转字符串）。"""
        return json.dumps(v, ensure_ascii=False, sort_keys=True)

    @classmethod
    def _merge_semantic(cls, a, b):
        """两条同 id 记录的字段级语义合并（对称：_merge_semantic(a,b)==_merge_semantic(b,a)）。

        规则（D1/RIG-9）：逐字段空值填补；两侧非空不等时，按 _TIME_FIELDS 固定优先级
        取最高位可判字段判较新侧胜出；无时间字段或判平 → 逐字段取字典序较大值。
        """
        win = None
        for f in cls._TIME_FIELDS:
            av, bv = (a or {}).get(f), (b or {}).get(f)
            if av and bv and av != bv:
                win = a if str(av) > str(bv) else b
                break
        merged = {}
        for k in list(dict.fromkeys(list((a or {}).keys()) + list((b or {}).keys()))):
            av, bv = (a or {}).get(k), (b or {}).get(k)
            if cls._is_empty(av):
                merged[k] = bv
            elif cls._is_empty(bv):
                merged[k] = av
            elif av == bv:
                merged[k] = av
            elif win is a:
                merged[k] = av
            elif win is b:
                merged[k] = bv
            else:
                merged[k] = av if cls._lex_key(av) > cls._lex_key(bv) else bv
        return merged

    @classmethod
    def _union_by_id(cls, items_a, items_b, id_key='id'):
        """按 id 并集（对称）：仅一侧有保留；两侧有 → _merge_semantic。

        返回列表按键排序（str(id|name)），保证参数交换/跨机输出顺序一致。
        """
        key_a = {(x.get(id_key) or x.get('name')): x for x in (items_a or []) if isinstance(x, dict)}
        key_b = {(x.get(id_key) or x.get('name')): x for x in (items_b or []) if isinstance(x, dict)}
        out = []
        for k in list(key_a.keys()) + [k for k in key_b if k not in key_a]:
            if k in key_a and k in key_b:
                out.append(cls._merge_semantic(key_a[k], key_b[k]))
            else:
                out.append(key_a.get(k, key_b.get(k)))
        return sorted(out, key=lambda x: str(x.get(id_key) or x.get('name') or ''))

    @classmethod
    def _union_snapshot(cls, local, remote):
        """snapshot.json 语义并集（D1）：4 实体维度按 id 并集不丢数据；
        hotspots/changelog 并集截断 max(len)（display-only）；stats total_* 重算、
        period 计数取较新侧；version/period/execution_mode 取较新侧。

        对称：_union_snapshot(local, remote) == _union_snapshot(remote, local)。
        """
        loc_t = str((local or {}).get('generated_at', ''))
        rem_t = str((remote or {}).get('generated_at', ''))
        base = local if loc_t >= rem_t else remote
        other = remote if base is local else local
        out = dict(base)
        for dim in ('providers', 'people', 'tools', 'llms'):
            out[dim] = cls._union_by_id((local or {}).get(dim, []), (remote or {}).get(dim, []))
        # hotspots: 同 id 合并（对称）→ date 降序 → 截断 max(len)
        hi = {}
        for h in ((local or {}).get('hotspots', []) + (remote or {}).get('hotspots', [])):
            if isinstance(h, dict) and h.get('id'):
                hi[h['id']] = cls._merge_semantic(hi.get(h['id'], {}), h)
        hs = sorted(hi.values(), key=lambda x: (str(x.get('date', '')), x.get('hot_score', 0)), reverse=True)
        max_hs = max(len((local or {}).get('hotspots', [])), len((remote or {}).get('hotspots', [])))
        out['hotspots'] = hs[:max_hs]
        # changelog: 按 (type,dimension,id) 并集，同键取 (time, 字典序) 较大；按键排序 → 截断 max(len)
        cl = {}
        for c in ((local or {}).get('changelog', []) + (remote or {}).get('changelog', [])):
            if isinstance(c, dict):
                ck = (c.get('type'), c.get('dimension'), c.get('id'))
                cur = cl.get(ck)
                if cur is None:
                    cl[ck] = c
                elif (str(c.get('time', '')), cls._lex_key(c)) > \
                        (str(cur.get('time', '')), cls._lex_key(cur)):
                    cl[ck] = c
        max_cl = max(len((local or {}).get('changelog', [])), len((remote or {}).get('changelog', [])))
        out['changelog'] = sorted(cl.values(),
                                  key=lambda c: (str(c.get('type')), str(c.get('dimension')), str(c.get('id'))))[:max_cl]
        # stats: total_* 重算 + 其余 period 计数取较新侧
        st = dict((other or {}).get('stats', {}) or {})
        st.update(dict((base or {}).get('stats', {}) or {}))
        st.update({
            'total_providers': len(out['providers']), 'total_people': len(out['people']),
            'total_tools': len(out['tools']), 'total_llms': len(out['llms']),
            'total_hotspots': len(out['hotspots']),
        })
        out['stats'] = st
        return out

    @classmethod
    def _union_twitter(cls, local, remote):
        """data/twitter.json 并集：targets 按 url/handle 并集，tweets 按 id 并集（对称有序）。"""
        lo, ro = local or {}, remote or {}
        base = lo if str(lo.get('generated_at', '')) >= str(ro.get('generated_at', '')) else ro
        out = dict(base)
        t_a = {(t.get('url') or t.get('handle')): t for t in (lo.get('targets', []) or []) if isinstance(t, dict)}
        t_b = {(t.get('url') or t.get('handle')): t for t in (ro.get('targets', []) or []) if isinstance(t, dict)}
        targets = []
        for k in list(t_a.keys()) + [k for k in t_b if k not in t_a]:
            if k in t_a and k in t_b:
                merged_t = dict(cls._merge_semantic(t_a[k], t_b[k]))
                tweets = cls._union_by_id(t_a[k].get('tweets', []), t_b[k].get('tweets', []), id_key='id')
                merged_t['tweets'] = tweets
                targets.append(merged_t)
            else:
                targets.append(t_a.get(k, t_b.get(k)))
        out['targets'] = sorted(targets, key=lambda x: str(x.get('url') or x.get('handle') or ''))
        return out

    def _git_show(self, ref, path):
        """git show <ref>:<path> → 内容文本；失败返回 None。"""
        r = self._git_run('show', f'{ref}:{path}', timeout=60)
        return r.stdout if r.returncode == 0 else None

    def _write_json_file(self, rel, obj, mode):
        """按文件既有格式写盘（mode: compact / pretty / min），供收敛解决使用。"""
        p = self.project_root / rel
        text = ''
        if mode == 'compact':        # snapshot.json / twitter? (writer 默认 indent=None)
            text = json.dumps(obj, ensure_ascii=False)
        elif mode == 'min':          # overview.json (writer separators=(',',':'))
            text = json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
        else:                        # timestamp.json / twitter.json pretty
            text = json.dumps(obj, ensure_ascii=False, indent=2)
        p.write_text(text, encoding='utf-8')

    def _resolve_converge_file(self, rel):
        """冲突白名单文件语义解决：读 HEAD/origin/main 两侧 blob → 并集 → 覆写 → git add。

        顺序约定：data/snapshot.json 先于 overview.json 解决（overview 重算需读已合并快照）。
        """
        local_txt = self._git_show('HEAD', rel)
        remote_txt = self._git_show('origin/main', rel)
        if local_txt is None or remote_txt is None:
            return False
        try:
            if rel == 'data/snapshot.json':
                merged = self._union_snapshot(json.loads(local_txt), json.loads(remote_txt))
                self._write_json_file(rel, merged, 'compact')
            elif rel == 'data/twitter.json':
                merged = self._union_twitter(json.loads(local_txt), json.loads(remote_txt))
                self._write_json_file(rel, merged, 'pretty')
            elif rel == 'overview.json':
                lo, ro = json.loads(local_txt), json.loads(remote_txt)
                newer = lo if str(lo.get('t', '')) >= str(ro.get('t', '')) else ro
                # 已合并快照（snapshot 若冲突已先行解决并写盘，否则读 HEAD 侧内容）
                snap_txt = (self.project_root / 'data' / 'snapshot.json').read_text(encoding='utf-8') \
                    if (self.project_root / 'data' / 'snapshot.json').exists() else local_txt
                snap = json.loads(snap_txt)
                hs = sorted(snap.get('hotspots', []),
                            key=lambda h: (str(h.get('date', '')), h.get('hot_score', 0)), reverse=True)[:3]
                s = dict(newer.get('s', {}) or {})
                s.update({'pr': len(snap.get('providers', [])), 'pe': len(snap.get('people', [])),
                          'to': len(snap.get('tools', [])), 'll': len(snap.get('llms', [])),
                          'ho': len(snap.get('hotspots', []))})
                ov = {'v': 1, 't': newer.get('t', snap.get('generated_at', '')),
                      'p': newer.get('p', snap.get('period', '')), 's': s,
                      'h': [{'d': h.get('date', ''), 't': h.get('title', '')} for h in hs],
                      'r': newer.get('r', 'success'), 'rd': newer.get('rd', '')}
                self._write_json_file(rel, ov, 'min')
            elif rel == 'timestamp.json':
                lo, ro = json.loads(local_txt), json.loads(remote_txt)
                ts = lo if str(lo.get('generated_at', '')) >= str(ro.get('generated_at', '')) else ro
                self._write_json_file(rel, ts, 'pretty')
            else:
                return False
        except Exception as e:
            self._print_warn(f'语义解决失败 {rel}: {e}')
            return False
        self._git_run('add', '--', rel)
        return True

    def _in_merge_state(self):
        return (self.project_root / '.git' / 'MERGE_HEAD').exists()

    def _converge_fork(self):
        """双端分叉自动收敛（D2, CL006 v1.1-r2）：语义并集 merge commit，全程无 force。

        流程：fetch → 状态判定（相等 return / 祖先 ff / 分叉继续）→ 脏工作区守护 →
        merge --no-commit --no-ff → 冲突文件集 ∈ 白名单则语义解决（含白名单外 → abort 人工）
        → merge commit → push。失败返回 False（调用方决定本地优先或 dead-letter）。
        finally 始终清理残留 merge/rebase 状态。
        """
        if getattr(self, '_skip_push', False):
            self._print_info('_skip_push 开启，跳过 _converge_fork')
            return False
        try:
            r = self._git_run('fetch', 'origin', 'main', timeout=90)
            if r.returncode != 0:
                self._print_warn(f'收敛 fetch 失败: {(r.stderr or "").strip()[:100]}')
                return False
            head = self._git_run('rev-parse', 'HEAD')
            remote = self._git_run('rev-parse', 'origin/main')
            if remote.returncode != 0:
                self._print_warn('origin/main 不存在，跳过收敛')
                return False
            if head.stdout.strip() == remote.stdout.strip():
                self._print_info('本地与远端一致，无需收敛')
                return True
            anc = self._git_run('merge-base', '--is-ancestor', 'HEAD', 'origin/main')
            if anc.returncode == 0:
                m = self._git_run('merge', '--ff-only', 'origin/main')
                if m.returncode == 0:
                    self._print_ok('收敛：fast-forward 已同步')
                    return True
                self._print_warn(f'收敛 ff 失败: {(m.stderr or "").strip()[:100]}')
                return False
            # 仅本地领先（远端无新提交）≠ 分叉: merge --no-ff 会得到 "Already up to date."
            # 然后 commit 无事可做 → 假告警。直接返回「无需收敛」。
            ahead_only = self._git_run('merge-base', '--is-ancestor', 'origin/main', 'HEAD')
            if ahead_only.returncode == 0:
                self._print_info('仅本地领先（远端无新提交），无需收敛')
                return True
            # 分叉：脏工作区守护
            st = self._git_run('status', '--porcelain')
            if st.returncode == 0 and st.stdout.strip():
                self._print_warn('工作区有未提交改动，跳过收敛（调用方应先行清理）')
                return False
            m = self._git_run('merge', 'origin/main', '--no-commit', '--no-ff')
            if m.returncode != 0:
                # 冲突预期；若无可冲突文件（merge 其他错误）→ abort 降级
                confl = self._git_run('diff', '--name-only', '--diff-filter=U')
                files = [ln.strip() for ln in (confl.stdout or '').splitlines() if ln.strip()]
                if not files:
                    self._print_warn(f'merge 失败: {(m.stderr or "").strip()[:150]}')
                    self._git_run('merge', '--abort')
                    return False
                bad = [f for f in files if f not in self._CONVERGE_WHITELIST]
                if bad:
                    self._git_run('merge', '--abort')
                    self._print_err(f'白名单外冲突，需人工 merge: {", ".join(bad)}')
                    self._write_dead_letter([], f'白名单外冲突 {", ".join(bad)}: 需人工 merge')
                    return False
                # 按序解决（snapshot 先于 overview）
                for rel in sorted(files, key=lambda f: (f != 'data/snapshot.json', f)):
                    if not self._resolve_converge_file(rel):
                        self._git_run('merge', '--abort')
                        return False
                left = self._git_run('diff', '--name-only', '--diff-filter=U')
                if left.stdout.strip():
                    self._print_warn(f'仍有未解决冲突: {left.stdout.strip()}')
                    self._git_run('merge', '--abort')
                    return False
            cm = self._git_run('commit', '-m', self._CONVERGE_MSG)
            if cm.returncode != 0:
                self._print_warn(f'收敛 merge commit 失败: {(cm.stderr or "").strip()[:150]}')
                self._git_run('merge', '--abort')
                return False
            p = self._git_run('push', 'origin', 'main', timeout=120)
            if p.returncode != 0:
                self._print_warn(f'收敛 push 失败: {(p.stderr or "").strip()[:150]}')
                return False
            self._print_ok('收敛完成（语义并集 merge commit 已推送）')
            return True
        except Exception as e:
            self._print_warn(f'收敛异常: {e}')
            return False
        finally:
            if self._in_merge_state():
                self._git_run('merge', '--abort')
            self._abort_rebase()

    def _auto_push(self, changelog, partial=False):
        """自动 commit + push。partial=True 时仅推送 timestamp.json"""
        # 测试/降级保护：_skip_push 时跳过一切 git 操作（含 partial 模式，防止测试污染历史）
        if getattr(self, '_skip_push', False):
            return
        # partial 模式：质量门禁失败，仅推送 timestamp.json 监控端点
        if partial:
            self._print_info('质量门禁未通过，仅推送 timestamp.json...')
            try:
                ts_path = self.project_root / 'timestamp.json'
                subprocess.run(['git', 'add', str(ts_path)], cwd=self.project_root,
                               check=True, capture_output=True)
                msg = 'auto-push@llm-radar: timestamp.json (quality gate failed)'
                r = subprocess.run(['git', 'commit', '-m', msg, '--', str(ts_path)],
                                   cwd=self.project_root, capture_output=True, text=True)
                if r.returncode != 0:
                    err = r.stderr.strip()
                    if 'nothing to commit' in err:
                        self._print_info('timestamp.json 无变更')
                    else:
                        self._print_err(f'commit 失败: {err}')
                    return
                subprocess.run(['git', 'push'], cwd=self.project_root,
                               check=True, capture_output=True)
                self._print_ok('timestamp.json 已推送')
            except subprocess.CalledProcessError as e:
                # CL006 v1.1-r2 (RIG-5/8)：push 被拒 → 丢弃未提交的质量失败生成文件
                # （run() 已写盘但未提交的 snapshot/overview，下轮重生成，丢弃无损）
                # → 工作区 clean 后走 _converge_fork 语义收敛
                self._print_warn(f'timestamp.json push 失败: {e}')
                for rel in ('data/snapshot.json', 'overview.json'):
                    self._git_run('checkout', '--', rel)
                if self._converge_fork():
                    self._print_ok('timestamp.json 推送经语义收敛完成')
                else:
                    self._write_dead_letter([], 'partial (quality-gate) push converge failed')
                    self._print_err('partial push 收敛失败，变更已存档 dead-letter')
            return

        # 正常模式
        if not changelog:
            self._print_info('无数据更新，跳过 auto-push')
            return
        count = sum(1 for c in changelog if c.get('type') in ('new', 'update'))
        if count == 0:
            self._print_info('无新增/更新实体，跳过 auto-push')
            return
        self._print_info(f'检测到 {count} 条变更，执行 auto-push...')
        paths = _auto_push_paths(self.project_root)
        try:
            subprocess.run(['git', 'add', '--'] + paths, cwd=self.project_root, check=True, capture_output=True)
        except subprocess.CalledProcessError as e:
            stderr = e.stderr.decode() if e.stderr else str(e)
            self._print_warn(f'git add 失败: {stderr[:200]}')
            return
        msg = f'auto-push@llm-radar: update data ({count} changes)'
        r = subprocess.run(['git', 'commit', '-m', msg, '--'] + paths,
                           cwd=self.project_root, capture_output=True, text=True)
        if r.returncode != 0:
            err = r.stderr.strip()
            if 'nothing to commit' in err:
                self._print_info('无变更需要提交')
                return
            if 'please tell me who you are' in err.lower() or 'user.name' in err:
                self._print_err('git 未配置 user 信息，请执行:')
                self._print_err('  git config user.name "admin"')
                self._print_err('  git config user.email "admin@llm-radar"')
                return
            self._print_warn(f'commit 失败: {err[:200]}')
            return
        self._push_with_recovery(changelog, msg)

    # ===== Fetch =====

    @classmethod
    def _chrome_candidates(cls):
        """本机 Chrome 二进制候选序（§7.6 不变量: 判定用的版本 与 真正启动的 binary 必须同源）。"""
        if sys.platform == "darwin":
            return ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]
        out = []
        for name in ("google-chrome", "google-chrome-stable", "chromium-browser", "chromium"):
            found = shutil.which(name)
            if found:
                out.append(found)
        return out

    @classmethod
    def _resolve_chrome_binary(cls):
        for p in cls._chrome_candidates():
            if os.path.exists(p):
                return p
        return None

    @staticmethod
    def _probe_version_text(path, timeout=15):
        """跑 `<path> --version`，返回 stdout+stderr 文本（任何异常/缺文件 → None）。"""
        try:
            if not path or not os.path.exists(path):
                return None
            r = subprocess.run([str(path), '--version'], capture_output=True, text=True, timeout=timeout)
        except Exception:
            return None
        return ((r.stdout or '') + (r.stderr or '')).strip() or None

    @staticmethod
    def _driver_major_version(path):
        """实跑 `<path> --version` 验明真身: 返回主版本号, 非驱动（脚本 wrapper/坏文件）→ None。

        2026-10-09 实锤: `~/.local/bin/chromedriver` 是 script-miner 的 chromedriver-manager
        CLI wrapper（不是驱动二进制）, 命令行含 `chromedriver` 字样但 `--version` 输出
        「❌ 未知命令」⇒ Selenium 报 `Can not connect to the Service`。
        只有输出匹配 `ChromeDriver <主版本>.` 才认。
        """
        if not path:
            return None
        try:
            if not os.path.exists(path):
                return None
            r = subprocess.run([str(path), '--version'], capture_output=True, text=True, timeout=15)
        except Exception:
            return None
        m = re.search(r'ChromeDriver\s+(\d+)\.', (r.stdout or '') + (r.stderr or ''))
        return int(m.group(1)) if m else None

    @classmethod
    def _chrome_full_version(cls):
        """本机 Chrome 的四段版本号（`Google Chrome 158.0.8127.36` → '158.0.8127.36'；取不到 → None）。"""
        for exe in cls._chrome_candidates():
            m = re.search(r'(\d+(?:\.\d+){1,3})', cls._probe_version_text(exe) or '')
            if m:
                return m.group(1)
        return None

    @classmethod
    def _chrome_major_version(cls):
        """本机 Chrome 主版本号（取不到 → None）。与 _resolve_chrome_binary 同候选序（§7.6）。"""
        full = cls._chrome_full_version()
        return int(full.split('.')[0]) if full else None

    @classmethod
    def _chromedriver_candidates(cls):
        """chromedriver 候选序（CL021 §7.1）: $CHROMEDRIVER(_PATH) → STABLE → ~/.wdm(新→旧) → PATH。

        STABLE = 守卫 `scripts/chromedriver_bootstrap.py` 写入的稳定指针（manager 已校验过的路径），
        插在环境变量之后、wdm 之前：**显式指定仍排第一**（优先级不变），同时让「守卫已装好但
        `lr` 入口没注入 $CHROMEDRIVER」的情况直接自愈（正是一次漂移事故的断点）。
        返回 [(path, source)]，source ∈ env / stable / wdm / path。
        """
        candidates = []
        for env_key in ('CHROMEDRIVER', 'CHROMEDRIVER_PATH'):
            if os.environ.get(env_key):
                candidates.append((os.environ[env_key], 'env'))
        stable = (Path.home() / 'Library' / 'Application Support' / 'llm-radar'
                  / 'chromedriver' / 'chromedriver')
        if stable.exists():
            candidates.append((str(stable), 'stable'))
        wdm = Path.home() / '.wdm' / 'drivers' / 'chromedriver'
        if wdm.is_dir():
            def _ver_key(p):
                m = re.search(r'/(\d+)\.(\d+)\.(\d+)\.(\d+)/', str(p))
                return tuple(int(x) for x in m.groups()) if m else (0, 0, 0, 0)
            candidates.extend((str(p), 'wdm') for p in
                              sorted(wdm.glob('*/*/chromedriver-*/chromedriver'),
                                     key=_ver_key, reverse=True))
        found = shutil.which('chromedriver')
        if found:
            candidates.append((found, 'path'))
        return candidates

    @classmethod
    def _probe_chromedriver(cls, warn_on_mismatch=True):
        """→ (path, source, major) | (None, None, None)。

        逐个实跑 --version 验明正身（拒同名 CLI wrapper），按 Chrome 主版本优选；全不匹配取首项。
        """
        probed, seen = [], set()
        for c, src in cls._chromedriver_candidates():
            real = os.path.realpath(c)
            if real in seen:
                continue
            seen.add(real)
            major = cls._driver_major_version(c)
            if major:
                probed.append((major, c, src))
        if not probed:
            return None, None, None
        want = cls._chrome_major_version()
        for major, c, src in probed:
            if want is None or major == want:
                return c, src, major
        major, c, src = probed[0]
        if warn_on_mismatch:
            # `--json` 模式不许污染 stdout（2026-11-10 实测: 这行把 `lr fetch --json` 的 stdout 顶到 263B,
            # 信封 58B + 本行 205B ⇒ 消费方解析失败）。走同一时流闸。
            print(f'{datetime.now().strftime("%Y-%m-%d %H:%M:%S")} ⚠️  chromedriver 主版本 {major} '
                  f'与本机 Chrome {want} 不匹配, 仍尝试使用: {c}', file=cls._log_stream())
        return c, src, major

    @classmethod
    def _driver_full_version(cls, path):
        """驱动四段版本号（`ChromeDriver 158.0.8127.36 (...)` → '158.0.8127.36'；取不到 → None）。"""
        m = re.search(r'ChromeDriver\s+(\d+(?:\.\d+){0,3})', cls._probe_version_text(path) or '')
        return m.group(1) if m else None

    @classmethod
    def _resolve_chromedriver(cls, warn_on_mismatch=True):
        """解析可用的 chromedriver **可执行文件**（逐个实跑 --version 验明正身, 按 Chrome 主版本优选）。

        只信 `shutil.which("chromedriver")` 会被同名 CLI wrapper 顶掉（2026-10-09 qbitai 降级根因），
        故候选序见 `_chromedriver_candidates`，再用 --version 过滤 + 主版本匹配。
        """
        path, _source, _major = cls._probe_chromedriver(warn_on_mismatch=warn_on_mismatch)
        return path

    _DRIVER_SOURCE_LABELS = {'env': '显式 $CHROMEDRIVER', 'stable': 'stable', 'wdm': 'wdm', 'path': 'PATH'}

    def _driver_gate(self, refresh=False):
        """CL021: chromedriver 版本闸门 —— 纯本地判定（只跑 --version, 不起浏览器）。

        返回 {'ok','blocked','reason','path','source','driver_major','chrome_major',
              'driver_full','chrome_full','detail'}：
          · Chrome 读不到版本 → ok, reason='chrome_missing'（不阻断, 交给 Selenium 自己的报错）
          · 解析不到驱动     → ok, reason='driver_missing'（不阻断, 保持 2026-10-09 起的语义）
          · 主版本不一致     → blocked=True, reason='driver_version_mismatch'
                              （LLM_RADAR_ALLOW_DRIVER_MISMATCH=1 时降级为单条 warn 并放行）
        结果缓存在 self._driver_gate_result：P1(run) 与 P2(fetch_all) 同轮只探测一次。
        """
        if self._driver_gate_result is not None and not refresh:
            return self._driver_gate_result
        gate = {'ok': True, 'blocked': False, 'reason': None, 'path': None, 'source': None,
                'driver_major': None, 'chrome_major': None,
                'driver_full': None, 'chrome_full': None, 'detail': None}
        want = self._chrome_major_version()
        gate['chrome_major'] = want
        if want is None:
            gate['reason'] = 'chrome_missing'
            self._driver_gate_result = gate
            return gate
        path, source, major = self._probe_chromedriver(warn_on_mismatch=False)
        gate.update(path=path, source=source, driver_major=major)
        if path is None:
            gate['reason'] = 'driver_missing'
            self._driver_gate_result = gate
            return gate
        if major == want:
            self._driver_gate_result = gate
            return gate

        # 主版本漂移: 版本号取 --version 原文四段（主版本一致、小版本不同也可能是真问题）
        gate['reason'] = 'driver_version_mismatch'
        gate['driver_full'] = self._driver_full_version(path)
        gate['chrome_full'] = self._chrome_full_version()
        gate['detail'] = (f'Chrome {gate["chrome_full"] or want} vs 驱动 {gate["driver_full"] or major}'
                          f'（{path}，来源 {self._DRIVER_SOURCE_LABELS.get(str(source or ""), str(source))}）')
        allow = os.environ.get('LLM_RADAR_ALLOW_DRIVER_MISMATCH', '').strip().lower() in ('1', 'true', 'yes')
        if allow:
            # 逃生阀: 显式诊断场景不得被闸门锁死（运维优先）, 但留一条 warn 留痕
            self._print_warn(f'chromedriver 版本漂移（已按 LLM_RADAR_ALLOW_DRIVER_MISMATCH 放行）: {gate["detail"]}')
            gate['reason'] = 'driver_version_mismatch_allowed'
        else:
            gate['blocked'] = True
            gate['ok'] = False
        self._driver_gate_result = gate
        return gate

    def _init_driver(self):
        """初始化 Selenium 无头浏览器（单例）"""
        if hasattr(self, '_driver') and self._driver:
            return self._driver
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service
            DRIVER_PATH = self._resolve_chromedriver()

            opts = Options()
            opts.add_argument('--headless=new')
            chrome_bin = self._resolve_chrome_binary()
            if chrome_bin:
                opts.binary_location = chrome_bin
            opts.add_argument('--no-sandbox')
            opts.add_argument('--disable-dev-shm-usage')
            opts.add_argument('--blink-settings=imagesEnabled=false')
            opts.add_argument('--window-size=1920,1080')
            opts.add_argument('--disable-gpu')
            # CL037: 本机 7890 在听才走代理（云主机 mihomo / Mac FlClash）；不在听时不加，保持直连语义
            proxy_arg = _local_proxy_server_arg()
            if proxy_arg:
                opts.add_argument(proxy_arg)
            opts.add_argument('user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36')
            opts.add_experimental_option('excludeSwitches', ['enable-automation'])
            service = Service(DRIVER_PATH)
            self._driver = webdriver.Chrome(service=service, options=opts)
            # 反检测：隐藏 webdriver 特征
            self._driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
                "source": "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});"
            })
            self._driver.execute_cdp_cmd("Network.enable", {})
            self._print_ok('Selenium 无头浏览器已启动')
            return self._driver
        except Exception as e:
            err_msg = str(e).split('\n')[0][:120]
            self._print_err(f'Selenium 初始化失败: {err_msg}')
            return None

    def _quit_driver(self):
        """关闭浏览器"""
        if hasattr(self, '_driver') and self._driver:
            try:
                self._driver.quit()
            except:
                pass
            self._driver = None

    def _selenium_extract(self, source_key):
        """用 Selenium 无头浏览器提取结构化文章列表（失败自动重试+重启驱动）"""
        import time
        source = SOURCES.get(source_key)
        scraper = SCRAPERS.get(source_key, {})
        driver = self._init_driver()
        if not driver:
            return None

        url = source['url']
        self._print_info(f'无头浏览器抓取 {source["name"]} ({url})')

        for attempt in range(2):  # 最多重试 1 次（含驱动重启）
            try:
                driver.set_page_load_timeout(FETCH_TIMEOUT_S)
                driver.get(url)
                # 等待页面加载
                wait_sel = scraper.get('wait_sel', 'body')
                from selenium.webdriver.common.by import By
                from selenium.webdriver.support.ui import WebDriverWait
                from selenium.webdriver.support import expected_conditions as EC
                WebDriverWait(driver, FETCH_TIMEOUT_S).until(EC.presence_of_element_located((By.CSS_SELECTOR, wait_sel)))
                time.sleep(1)

                # 对 JS 懒加载的页面，滚动到底部触发加载
                if scraper.get('scroll'):
                    driver.execute_script('window.scrollTo(0, document.body.scrollHeight);')
                    time.sleep(2)
                    driver.execute_script('window.scrollTo(0, document.body.scrollHeight / 2);')
                    time.sleep(1)

                # 提取文章列表
                articles = []
                seen_urls = set()
                link_filter = scraper.get('link_filter')

                # 先尝试 CSS 选择器精确提取
                title_sel = scraper.get('title_sel')

                if title_sel:
                    title_els = driver.find_elements(By.CSS_SELECTOR, title_sel)
                    for el in title_els:
                        title = el.text.strip()
                        href = el.get_attribute('href') or ''
                        if not title or len(title) < 8 or not href:
                            continue
                        if href in seen_urls:
                            continue
                        if link_filter and not link_filter(href):
                            continue
                        # 尝试取日期（先看父节点, 再退一级: 标题 a 常在 h4 内, 而 .time 在更外层容器）
                        date_text = ''
                        date_sel = scraper.get('date_sel')
                        if date_sel:
                            try:
                                scope = el.find_element(By.XPATH, '..')
                                try:
                                    date_el = scope.find_element(By.CSS_SELECTOR, date_sel)
                                except Exception:
                                    date_el = scope.find_element(By.XPATH, '..').find_element(By.CSS_SELECTOR, date_sel)
                                date_text = date_el.text.strip() or date_el.get_attribute('datetime') or ''
                            except:
                                pass
                        seen_urls.add(href)
                        articles.append({'title': title, 'url': href, 'date': date_text})

                # 如果选择器没取到，fallback 到通用检测（所有 > 15 字符的链接）
                if len(articles) < 3:
                    all_links = driver.find_elements(By.TAG_NAME, 'a')
                    for el in all_links:
                        title = el.text.strip()
                        href = el.get_attribute('href') or ''
                        if not title or len(title) < 12 or not href or href.startswith('javascript'):
                            continue
                        if href in seen_urls:
                            continue
                        if link_filter and not link_filter(href):
                            continue
                        seen_urls.add(href)
                        articles.append({'title': title, 'url': href, 'date': ''})

                # 格式化输出
                fetched = datetime.now().strftime('%Y-%m-%d')
                lines = [f'# {source["name"]} — {len(articles)} 篇文章（抓取时间: {fetched}）']
                for i, a in enumerate(articles[:20], 1):
                    date_str = f' ({a["date"]})' if a.get('date') else f' ({fetched})'
                    lines.append(f'{i}. [{a["title"]}]({a["url"]}){date_str}')
                structured = '\n'.join(lines)

                # 同时也提取页面纯文本（给 LLM 提供正文上下文）
                page_text = driver.find_element(By.TAG_NAME, 'body').text[:3000]
                # 去除过短的噪音行
                body_lines = [l.strip() for l in page_text.split('\n') if len(l.strip()) > 20]
                page_text_clean = '\n'.join(body_lines[:80])

                text_lines = [f'--- {source["name"]} ({url}) ---']
                for a in articles[:10]:
                    text_lines.append(a['title'])
                text_fallback = '\n'.join(text_lines)

                self._print_ok(f'{source["name"]} 抓取成功，{len(articles)} 篇文章')
                return {
                    'source': source_key,
                    'name': source['name'],
                    'url': url,
                    'articles': articles[:20],
                    'content': structured + '\n\n' + text_fallback + '\n\n' + page_text_clean,
                    'fetched_at': datetime.now().isoformat(),
                }

            except Exception as e:
                err_msg = str(e).split('\n')[0][:100] if str(e) else '驱动崩溃'
                if attempt == 0:
                    self._print_warn(f'Selenium 失败 ({err_msg})，重启驱动重试...')
                    self._quit_driver()
                    driver = self._init_driver()
                    if not driver:
                        break
                else:
                    self._print_err(f'Selenium 重试也失败: {err_msg}')
                    return None

    def fetch_source(self, source_key):
        """抓取单个新闻源（Selenium 无头模式，失败则跳过）"""
        source = SOURCES.get(source_key)
        if not source:
            self._print_err(f'未知新闻源: {source_key}')
            return None

        # 优先 Selenium
        result = self._selenium_extract(source_key)
        if result:
            return result



    def fetch_all(self, source_keys=None):
        """抓取所有新闻源（跳过已降级源; 海外源需要 FlClash 代理, 未运行则按需拉起）。

        被跳过的源记入 self.fetch_skipped（key → 'degraded' / 'no_flclash'）,
        由 run() 交给 _observe 时**不计失败**——「跳过」不是故障, 计失败会让源走向永久降级。
        """
        explicit = source_keys is not None   # 显式点名单源（诊断/补采）→ 尊重操作者意图, 不套降级跳过
        if source_keys is None:
            source_keys = list(SOURCES.keys())
        self.fetch_skipped = {}
        # [Gate] CL021: 驱动版本漂移 ⇒ 目标源全部按「跳过」处理并立即返回（不拉起浏览器、不进 2s 节流）。
        # 位置硬约束（评审 DR-2）: 必须在上面 `self.fetch_skipped = {}` 的重置**之后**判定 ——
        # 放在重置之前会把 P1(run) 预置的 skip 标记清空，AC-1 的 last_skipped 断言随之失败。
        gate = self._driver_gate()
        if gate['blocked']:
            for key in source_keys:
                self.fetch_skipped[key] = 'driver_version_mismatch'
            self._print_err(f'chromedriver 版本漂移: {gate["detail"]} ⇒ 本轮不抓取（0 次重试）')
            return []

        # 加载源健康状态（降级源只在冷却窗口内跳过; 超窗放行重试, 见 _degraded_in_cooldown）
        degraded = set()
        metrics_path = self.data_dir / 'metrics.json'
        if metrics_path.exists():
            try:
                metrics = json.loads(metrics_path.read_text())
                source_health = metrics.get('source_health', {})
                for key, h in source_health.items():
                    if (h.get('consecutive_fails', 0) >= DEGRADED_FAILS
                            and self._degraded_in_cooldown(h.get('last_time'))):
                        degraded.add(key)
            except:
                pass

        if degraded and explicit:
            named = [k for k in source_keys if k in degraded]
            if named:
                self._print_warn(f'显式点名已降级源, 本轮放行重试: {", ".join(named)}')
        elif degraded:
            self._print_warn(f'跳过 {len(degraded)} 个已降级源: {", ".join(degraded)}')
            for key in degraded:
                self.fetch_skipped[key] = 'degraded'
            source_keys = [k for k in source_keys if k not in degraded]

        # FlClash 代理（海外源需要）: 就绪失败 → 跳过且不计失败。
        # Q-1(2026-10-24, CL151 review): 「进程在」≠「代理通」⇒ 无论是否在运行都走 ensure
        # （已在运行且端口通时即时返回, 不会重复拉起; 端口不通则 helper 判 not_ready）
        NEEDS_FLCLASH = {'github-trending', 'huggingface'}
        blocked = [k for k in source_keys if k in NEEDS_FLCLASH]
        if blocked:
            was_running = _is_flclash_running()
            if _ensure_flclash_ready():
                self._flclash_owned = not was_running
                if self._flclash_owned:
                    self._print_ok(f'FlClash 已按需拉起（{", ".join(blocked)} 需要代理）, 采集后释放')
                else:
                    self._print_info(f'FlClash 已在运行且端口就绪（{", ".join(blocked)} 需要代理）, 沿用外部实例')
            else:
                self._print_warn(f'FlClash 未能就绪（进程在={was_running}）, 跳过海外源: {", ".join(blocked)}')
                for key in blocked:
                    self.fetch_skipped[key] = 'no_flclash'
                source_keys = [k for k in source_keys if k not in NEEDS_FLCLASH]

        results = []
        for key in source_keys:
            result = self.fetch_source(key)
            if result:
                results.append(result)
            time.sleep(2)  # 避免请求过快

        # 缓存抓取结果
        cache = {
            'fetched_at': datetime.now().isoformat(),
            'sources': results,
        }
        self.fetch_cache_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.fetch_cache_path, 'w', encoding='utf-8') as f:
            json.dump(cache, f, ensure_ascii=False, indent=2)

        self._print_ok(f'抓取完成，{len(results)}/{len(source_keys)} 个源成功')
        return results

    def _degraded_in_cooldown(self, last_time):
        """已降级源是否仍在冷却窗口内（窗口外 → 本轮放行重试一次）。

        没有这一步, 任何一次环境类故障（代理没开 / chromedriver 版本不匹配 / 网络抖动）
        都会把源推进「连续失败 ≥3」的永久跳过态, 只能人工 reset-health 复活。
        last_time 只由**真实尝试**更新（跳过不写）, 否则冷却窗口会被跳过一次次顶开。
        """
        if DEGRADED_RETRY_HOURS <= 0:
            return True
        if not last_time:
            return False
        try:
            last = datetime.fromisoformat(str(last_time))
        except (TypeError, ValueError):
            return False
        return (datetime.now() - last).total_seconds() < DEGRADED_RETRY_HOURS * 3600

    def release_flclash_if_owned(self):
        """采集后释放「本轮由本采集器拉起」的 FlClash; 原本就在运行的（非本进程拉起）不动。"""
        if not self._flclash_owned:
            return False
        self._flclash_owned = False
        if _release_flclash():
            self._print_ok('FlClash 已释放（本轮按需拉起）')
            return True
        self._print_warn('FlClash 释放失败（仍在运行, 见 stderr 诊断）')
        return False

    # ===== Extract =====
    def extract_entities(self, fetch_results):
        """使用 LLM 从新闻中提取实体"""
        if not self.api_key:
            self._print_err('API key 未配置，无法提取实体')
            self._note_error('auth_missing', 'DEEPSEEK_API_KEY 未配置，无法提取实体')
            return None

        # 合并所有源的内容
        combined = ''
        for r in fetch_results:
            combined += f'\n\n--- {r["name"]} ({r["url"]}) ---\n{r["content"]}'

        # 截取避免 token 超限 (deepseek-chat 支持长输入, 12000 字符实测稳定)
        combined = combined[:12000]

        system_prompt = """你是一个 LLM 行业情报分析助手。从新闻内容中提取以下 5 类实体：厂商、人物、工具、大模型、热点。

输出 JSON 格式，严格按以下结构：
```json
{
  "providers": [{"id": "英文标识", "name": "中文名", "country": "国家", "hot_score": 0-100, "hot_level": "爆热/高热/温热/平稳/冷淡", "last_event": "事件摘要", "last_event_date": "YYYY-MM-DD", "last_event_url": "", "flagship_models": [], "key_people": [], "focus_areas": [], "confidence": "high/medium/low"}],
  "people": [{"id": "英文标识", "name": "中文名", "name_en": "英文名", "title": "头衔", "employer_id": "厂商id", "influence_level": "行业领袖/核心人物/活跃人物/新锐", "hot_score": 0-100, "hot_level": "爆热/高热/温热/平稳/冷淡", "recent_activity": "动态摘要", "recent_activity_date": "YYYY-MM-DD", "recent_activity_url": "", "known_for": [], "related_providers": [], "related_llms": [], "confidence": "high/medium/low"}],
  "tools": [{"id": "英文标识", "name": "名称", "category": "分类", "website": "", "github": "", "description": "", "pricing_model": "开源免费/Freemium/商业/API 按量", "maturity": "实验/可用/生产就绪", "hot_score": 0-100, "hot_level": "爆热/高热/温热/平稳/冷淡", "last_update": "更新摘要", "last_update_date": "YYYY-MM-DD", "last_update_url": "", "related_providers": [], "related_llms": [], "confidence": "high/medium/low"}],
  "llms": [{"id": "英文标识", "name": "名称", "provider_id": "厂商id", "family": "系列", "type": "类型", "open_weights": false, "tier": "旗舰/主力/轻量/专用", "capabilities": [], "status": "发布/预览/公测/已下线", "hot_score": 0-100, "hot_level": "爆热/高热/温热/平稳/冷淡", "hot_reason": "热度原因", "last_event": "事件摘要", "last_event_date": "YYYY-MM-DD", "last_event_url": "", "related_people": [], "confidence": "high/medium/low"}]
}
```

规则：
1. 只提取有实质动态的实体（新发布、重大更新、融资、人员变动）
2. hot_score 基于新闻出现频率和重要性判断
3. 无法确认的信息标记 confidence: "low"
4. ID 使用英文小写+连字符格式
5. 日期使用 YYYY-MM-DD 格式
6. 不要编造数据，只提取新闻中明确提到的信息
7. **URL 硬规则**：
   - 必须填写完整可访问的文章链接（含协议和路径），如 https://www.qbitai.com/2026/07/12345.html
   - ❌ 禁止：裸域名（qbitai.com）、截断（.../article/...）、占位符（xxx/example/localhost）
   - 文章标题/列表中的实体，必须使用该文章的真实 URL
   - 间接提及的头部实体（如腾讯、字节、OpenAI 等常在正文出现但不在文章标题的实体）：从新闻源首页 URL 中任选一个可访问的源 URL 填入（如 https://www.qbitai.com/ 或该源的文章列表 URL），【禁止留空】
   - 实在无法关联任何源时，可填该实体在正文中出现的最相关新闻源的首页 URL 作为兜底
   - 仅当完全没有可关联的源时才允许留空字符串 ""
8. **时效硬规则**：
   - 日期字段必须使用新闻中明确出现的日期，禁止编造
   - 优先当前日期前后 48h 内的事件
   - 超过 7 天的旧事件【绝对不提取】
   - 示例：今天是 2026-07-11，不要提取任何日期早于 2026-07-04 的事件
9. **key_people 强制规则**：
   - 只要新闻中提到该厂商的高管/创始人/核心研究人员，必须填写 key_people
   - key_people 格式：["姓名-头衔", ...]，如 ["Sam Altman-CEO", "Greg Brockman-董事长"]
   - 头部厂商（OpenAI, Google, 微软, Meta, 阿里, 腾讯, 字节, 百度, 华为等）不要留空
   - 新闻中未明确点名高管的厂商：从 context/已知信息中推断 1-2 位核心人物填入，如无法推断则填该厂商最知名创始人/CEO，并将该实体 confidence 标记为 low 级别"""

        user_prompt = f"""当前日期: {datetime.now().strftime('%Y-%m-%d')}

请从以下 LLM 行业新闻中提取实体，严格使用当前日期判断时效性：

{combined}

请输出 JSON 格式的结果，包含 providers、people、tools、llms、hotspots 五个数组。热点事件的 date 字段必须与新闻中的日期一致。

hotspots 数组中每个元素格式：
```json
{{"id": "英文标识", "title": "中文标题", "summary": "50-100字简报", "date": "YYYY-MM-DD", "source": "来源名称", "url": "完整原文链接(必须包含完整路径，不能只是门户首页)", "related_providers": ["厂商id"], "related_people": ["人物id"], "related_tools": ["工具id"], "related_llms": ["模型id"]}}
```
热点为近期最重要/最受关注的 3-5 条行业事件（优先提取最近 48 小时内的，超过 7 天的不提取）。"""

        self._print_info('调用 LLM 提取实体...')
        start_time = time.time()

        # 直接调用 DeepSeek API
        result = self._call_deepseek(system_prompt, user_prompt)

        # 如果 LLM 回复较大，增加 max_tokens 重试保证完整性
        content = result.get('content', '') if result else ''
        if content and len(content) > 7000:
            self._print_info(f'LLM 输出较大 ({len(content)} 字符)，使用高 token 限制重试...')
            retry = self._call_deepseek(system_prompt, user_prompt, max_tokens=16000)
            if retry and not retry.get('error'):
                result = retry
                content = retry.get('content', '')

        duration = round(time.time() - start_time, 1)

        if not result or result.get('error'):
            self._print_err(f'LLM 调用失败: {result.get("error") if result else "未知错误"}')
            return None

        # 解析 JSON 输出
        if not content:
            content = result.get('content', '')
        entities = self._parse_json_output(content)
        if entities:
            total = sum(len(entities.get(k, [])) for k in ['providers', 'people', 'tools', 'llms'])
            self._print_ok(f'实体提取完成，耗时 {duration}s，共 {total} 个实体')
            return entities
        else:
            # 重试最多 3 次：复用完整 prompt，末尾强调纯 JSON
            # 2026-08-10 修复: DeepSeek 长 prompt 偶发返回空 content(finish=length 计满 token),
            # 单次重试成功率低, 改为 5 次重试; 2026-09-02 LLM-RADAR-CL005: 5→3 次
            # （重试耗时 ~54s/次, 3 次后 LLM 阶段 ~216s, 总耗时 <300s 保证 heal 预算）
            for retry_i in range(1, 4):
                self._print_warn(f'JSON 解析失败, 重试 {retry_i}/3...')
                retry_prompt = user_prompt + '\n\n只输出 JSON，不要使用 markdown 代码块包裹，不要添加任何说明文字。'
                retry_result = self._call_deepseek(system_prompt, retry_prompt)
                if not retry_result or retry_result.get('error'):
                    self._print_err(f'重试 {retry_i}/3 LLM 调用失败')
                    continue
                retry_content = retry_result.get('content', '')
                if not retry_content:
                    self._print_warn(f'重试 {retry_i}/3 返回空内容 (finish_reason=length 计满 token)，跳过解析')
                    continue
                retry_entities = self._parse_json_output(retry_content)
                if retry_entities:
                    self._print_ok(f'重试成功，耗时 {round(time.time() - start_time, 1)}s')
                    return retry_entities
            self._print_err(f'实体提取失败（已重试 3 次）')
            if not self._last_error:   # 已有 auth/model/network 根因时不覆盖（根因优先）
                self._note_error('empty' if not content else 'parse',
                                 f'LLM 输出 {len(content or "")} 字符，JSON 解析失败')
            self._print_info(f'LLM 输出前 500 字符: {content[:500]}')
            return None

    def _parse_json_output(self, content):
        """尝试多种方式解析 LLM 输出的 JSON，支持截断修复"""
        import re
        if not content:
            return None
        # 1. 提取 ```json ... ``` 块
        json_match = re.search(r'```json\s*([\s\S]*?)\s*```', content)
        if json_match:
            text = json_match.group(1).strip()
            result = self._try_parse_json(text)
            if result:
                return result
        # 2. 尝试直接解析全文
        result = self._try_parse_json(content.strip())
        if result:
            return result
        # 3. 尝试修复截断的 JSON
        result = self._try_fix_truncated_json(content)
        if result:
            return result
        return None

    def _try_parse_json(self, text):
        """尝试解析 JSON，成功返回对象，失败返回 None"""
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        # 尝试宽松模式：允许控制字符
        try:
            return json.loads(text, strict=False)
        except json.JSONDecodeError:
            return None

    def _try_fix_truncated_json(self, text):
        """修复截断的 JSON：补齐缺失的结束括号"""
        start = text.find('{')
        if start == -1:
            return None
        text = text[start:]
        stack = []
        i = 0
        in_string = False
        escape = False
        last_good_end = 0
        while i < len(text):
            ch = text[i]
            if escape:
                escape = False
                i += 1
                continue
            if ch == '\\' and in_string:
                escape = True
                i += 1
                continue
            if ch == '"' and not escape:
                in_string = not in_string
                i += 1
                continue
            if in_string:
                i += 1
                continue
            if ch in '{[':
                stack.append(ch)
            elif ch == '}':
                if stack and stack[-1] == '{':
                    stack.pop()
                    last_good_end = i + 1
                else:
                    break
            elif ch == ']':
                if stack and stack[-1] == '[':
                    stack.pop()
                    last_good_end = i + 1
                else:
                    break
            i += 1
        # 如果没有任何闭合括号，尝试从字符串边界截断
        if not last_good_end:
            # 找到最后一个完整键值对的位置，截断未闭合的字符串
            i = len(text) - 1
            while i >= 0 and text[i] != '"':
                i -= 1
            if i > 0:
                candidate = text[:i]  # 去掉未闭合的字符串内容
                candidate += '"'      # 闭合字符串
            else:
                candidate = text
        else:
            candidate = text[:last_good_end]
        # 补齐 stack 中缺失的结束符
        for ch in reversed(stack):
            candidate += '}' if ch == '{' else ']'
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            return None

    def _enhance_hotspots(self, hotspots, max_count=5):
        """对 Top-N 热点从原文 URL 抓取全文，用 LLM 生成高质量摘要。

        - 跳过无 URL 的热点
        - 抓取/LLM 失败时保留原始 summary
        """
        if not hotspots:
            return hotspots

        # 按 hot_score 降序，取 Top-N
        sorted_hs = sorted(hotspots, key=lambda h: h.get('hot_score', 0), reverse=True)
        targets = sorted_hs[:max_count]

        enhanced = 0
        for h in targets:
            url = (h.get('url') or '').strip()
            if not url or not url.startswith('http'):
                continue

            title = h.get('title', '')
            try:
                import requests  # §11.1-2 惰性 import（模块级已撤，勿加回）
                resp = requests.get(url, timeout=FETCH_TIMEOUT_S, headers={
                    'User-Agent': 'Mozilla/5.0 (compatible; LLMRadar/1.0)'
                })
                resp.raise_for_status()
                text = re.sub(r'<[^>]+>', ' ', resp.text)
                text = re.sub(r'\s+', ' ', text).strip()
                content = text[:3000]
            except Exception:
                continue

            if len(content) < 100:
                continue

            try:
                sys_prompt = (
                    '你是一个科技新闻编辑。基于以下文章全文，为目标标题生成一条 80 字以内的中文摘要。'
                    '要求：包含谁+做了什么+为什么重要；不要重复标题；'
                    '不要出现「本文」「据报道」等套话；一句话完成。'
                )
                user_prompt = f"标题：{title}\n\n全文：{content}"
                result = self._call_deepseek(sys_prompt, user_prompt, max_tokens=200)
                if result and not result.get('error'):
                    new_summary = result.get('content', '').strip()
                    if new_summary and len(new_summary) >= 10:
                        h['summary'] = new_summary
                        enhanced += 1
            except Exception:
                pass

        if enhanced:
            self._print_ok(f'热点摘要增强: {enhanced}/{len(targets)} 条已优化')
        return hotspots

    # ===== Merge =====
    def merge_entities(self, new_entities, quality_ok=True):
        """将新实体合并到 snapshot.json。quality_ok=False 时跳过存档只写 timestamp。"""
        if not new_entities:
            self._print_warn('无新实体可合并')
            return None

        # 读取现有快照
        snapshot = self._load_snapshot()

        now = datetime.now().isoformat()
        today = datetime.now().strftime('%Y-%m-%d')
        changelog = []
        # CL018：两处合并点（入口名键 / 尾部模糊去重）共用同一别名表，按维度隔离
        alias_out = {}

        for dimension in ['providers', 'people', 'tools', 'llms', 'hotspots']:
            existing = {e["id"]: e for e in snapshot.get(dimension, []) if e.get("id")}
            new_items = new_entities.get(dimension, [])

            for item in new_items:
                item_id = item.get('id')
                if not item_id:
                    continue

                if item_id in existing:
                    # 更新现有实体（按 id 匹配）
                    old = existing[item_id]
                    updated = self._merge_single(old, item)
                    updated['updated_at'] = now
                    existing[item_id] = updated

                    # 记录变更
                    summary = self._format_changelog_summary(updated, old)
                    if summary:
                        changelog.append({
                            'type': 'update',
                            'dimension': dimension,
                            'id': item_id,
                            'name': updated.get('name', ''),
                            'dim_label': DIM_LABELS.get(dimension, dimension),
                            'summary': summary,
                            'date': today,
                            'time': datetime.now().strftime('%H:%M:%S'),
                            'url': item.get('last_event_url') or item.get('recent_activity_url') or item.get('last_update_url') or '',
                        })
                else:
                    # 按 name 匹配：不同 ID 但同归一键的实体合并（CL018：空格/全半角变体）
                    key = self._entity_norm_key(item.get('name', ''))
                    matched = None
                    if key:                                   # 空键不参与分组（T7）
                        for eid, e in existing.items():
                            if self._entity_norm_key(e.get('name', '')) == key:
                                matched = e
                                break
                    if matched:
                        # 合并到已有实体，保留原 ID（alias 供 related_* 重映射）
                        old = matched
                        updated = self._merge_single_prefer_newer(old, item)
                        updated['updated_at'] = now
                        updated['id'] = old['id']             # 兜底：合并不改身份
                        existing[old['id']] = updated
                        alias_out.setdefault(dimension, {})[item_id] = old['id']
                        summary = self._format_changelog_summary(updated, old)
                        if summary:
                            changelog.append({
                                'type': 'update', 'dimension': dimension, 'id': old['id'],
                                'name': updated.get('name', ''),
                                'dim_label': DIM_LABELS.get(dimension, dimension),
                                'summary': summary, 'date': today,
                                'time': datetime.now().strftime('%H:%M:%S'),
                                'url': item.get('last_event_url') or item.get('recent_activity_url') or item.get('last_update_url') or '',
                            })
                    else:
                        # 新增实体：日期有效性过滤（>14 天的新实体拒绝入库）
                        date_str = (item.get('last_event_date') or
                                    item.get('recent_activity_date') or
                                    item.get('last_update_date') or '')
                        if date_str and len(date_str) >= 10:
                            try:
                                event_dt = datetime.strptime(date_str[:10], '%Y-%m-%d')
                                days_old = (datetime.now() - event_dt).days
                                if days_old > 14:
                                    self._print_info(
                                        f'跳过过期新实体: {item.get("name","")} '
                                        f'({date_str[:10]}, {days_old}天前)'
                                    )
                                    continue
                            except (ValueError, TypeError):
                                pass  # 无法解析日期，允许入库

                        item['updated_at'] = now
                        existing[item_id] = item
                        summary = self._format_changelog_summary(item)
                        changelog.append({
                            'type': 'new',
                            'dimension': dimension,
                            'id': item_id,
                            'name': item.get('name', ''),
                            'dim_label': DIM_LABELS.get(dimension, dimension),
                            'summary': summary,
                            'date': today,
                            'time': datetime.now().strftime('%H:%M:%S'),
                            'url': item.get('last_event_url') or item.get('recent_activity_url') or item.get('last_update_url') or '',
                        })

            snapshot[dimension] = list(existing.values())

        # ---- 模糊名称去重: 合并别名/变体 ----
        dedup_count = 0
        for dim in ['providers', 'people', 'tools', 'llms']:
            before = len(snapshot.get(dim, []))
            snapshot[dim] = self._fuzzy_name_dedup(snapshot.get(dim, []), alias_out.setdefault(dim, {}))
            after = len(snapshot.get(dim, []))
            dedup_count += (before - after)
        if dedup_count:
            self._print_info(f'模糊去重: 合并 {dedup_count} 个重复实体')

        # ---- 引用重映射 (CL018 RIG-3): 把被吞条目的 id 回填到 related_* 字段 ----
        # 字段 → 目标维度（硬编码，不做模糊匹配）；一对一替换 ⇒ 引用总数守恒；
        # 替换后按首次出现去重保序（同维度内 alias 可能把两个引用并成一个）。
        ref_fields = {'related_providers': 'providers', 'related_people': 'people',
                      'related_tools': 'tools', 'related_llms': 'llms'}
        remap_fields = 0
        for dim in ['providers', 'people', 'tools', 'llms', 'hotspots']:
            for ent in snapshot.get(dim, []) or []:
                for field, target_dim in ref_fields.items():
                    vals = ent.get(field)
                    if not isinstance(vals, list) or not vals:
                        continue
                    amap = alias_out.get(target_dim) or {}
                    if not amap:
                        continue
                    out, seen, changed = [], set(), False
                    for v in vals:
                        nv = amap.get(v, v)
                        if nv != v or nv in seen:
                            changed = True
                        if nv in seen:
                            continue
                        seen.add(nv)
                        out.append(nv)
                    if changed:
                        ent[field] = out
                        remap_fields += 1
        if remap_fields:
            self._print_info(f'引用重映射: 更新 {remap_fields} 个 related_* 字段')

        # ---- 引用归一 (C1 2026-12-06): 抽取侧写出的显示名 → 现存实体 id ----
        # 只做「归一键能唯一对上」的改写（'Claude' → claude、'Mira Murati' → mira-murati）；
        # 已归档 / 纯噪声一律原样保留 —— 丢弃是有损决策，需要单独立项。
        ref_norm_fixed, ref_still_dangling = self._normalize_related_refs(snapshot)
        if ref_norm_fixed:
            self._print_info(f'引用归一: 修正 {ref_norm_fixed} 个 related_* 引用')
        if ref_still_dangling:
            self._print_info(f'引用悬空: 仍有 {ref_still_dangling} 个引用对不上现存实体（未改写）')

        # ---- 时间衰减: 对所有实体应用热度时间衰减 ----
        decay_count = 0
        for dim in ['providers', 'people', 'tools', 'llms']:
            items = snapshot.get(dim, [])
            for item in items:
                old_score = item.get('hot_score', 0)
                self._apply_time_decay(item)
                if item.get('hot_score', 0) != old_score:
                    decay_count += 1
        if decay_count:
            self._print_info(f'时间衰减: {decay_count} 个实体热度已调整')

        # ---- 数据留存: 最多 100 条 + 最近 15 天滑动窗口 ----
        retention_dims = ['providers', 'people', 'tools', 'llms', 'hotspots']
        archive_count = 0
        for dim in retention_dims:
            items = snapshot.get(dim, [])
            if len(items) <= 100:
                continue
            # 转成 (item, 日期) 列表，日期取 last_event_date / recent_activity / last_update / date / updated_at
            _cutoff = (datetime.now() - timedelta(days=15)).strftime('%Y-%m-%d')
            kept = []
            removed = []
            for item in items:
                d = item.get('last_event_date') or item.get('recent_activity_date') or item.get('last_update_date') or item.get('date') or item.get('updated_at', '')
                d_str = d[:10] if d and len(d) >= 10 else ''
                if d_str >= _cutoff:
                    kept.append(item)
                else:
                    removed.append(item)
            # 如果 15 天内数据仍超 100，按时间倒序取最新 100 条
            if len(kept) > 100:
                kept.sort(key=lambda x: (
                    x.get('last_event_date') or x.get('recent_activity_date') or
                    x.get('last_update_date') or x.get('date') or x.get('updated_at', '')
                ) or '', reverse=True)
                kept = kept[:100]
            # 归档移除的数据
            if removed:
                archive_count += len(removed)
                self._archive_items(dim, removed)
            snapshot[dim] = kept

        self._print_info(f'数据留存: {archive_count} 条过期数据已归档')

        # 过滤 changelog：实体已归档的条目丢弃
        active_ids = {}
        for dim in ['providers', 'people', 'tools', 'llms', 'hotspots']:
            active_ids[dim] = {e.get('id', '') for e in snapshot.get(dim, []) if e.get('id')}
        existing_changelog = snapshot.get('changelog', [])
        existing_changelog.extend(changelog)
        filtered = [
            e for e in existing_changelog
            if not e.get('id')  # 无 id 的摘要保留（旧格式兼容，不可跳转）
            or (e.get('dimension', '') and e.get('id') in active_ids.get(e.get('dimension', ''), set()))
        ]
        snapshot['changelog'] = filtered[-100:]

        # 更新 stats（CL018 §2.2.4：只计「本轮 × 存活 × 按 (dimension,id) 去重」的条目，
        # 避免实体已归档仍计数、同轮同实体两次 update 被计成 2）
        _round_changelog = list(changelog)
        _round_pairs = {(c.get('dimension'), c.get('id')) for c in _round_changelog}
        _alive = [c for c in snapshot.get('changelog', [])
                  if not c.get('id') or (c.get('dimension'), c.get('id')) in _round_pairs]
        _new_ids = {(c.get('dimension'), c.get('id')) for c in _alive if c.get('type') == 'new'}
        _upd_ids = {(c.get('dimension'), c.get('id')) for c in _alive if c.get('type') == 'update'}
        snapshot['stats'] = {
            'total_providers': len(snapshot.get('providers', [])),
            'total_people': len(snapshot.get('people', [])),
            'total_tools': len(snapshot.get('tools', [])),
            'total_llms': len(snapshot.get('llms', [])),
            'total_hotspots': len(snapshot.get('hotspots', [])),
            'new_this_period': len(_new_ids),
            'updated_this_period': len(_upd_ids),
            'removed_this_period': 0,
        }

        snapshot['generated_at'] = now
        snapshot['period'] = f'{(datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")} ~ {today}'

        # 保存快照（始终写盘，数据新鲜度优先；质量门禁只控制 auto-push 是否完整推送）
        self._save_snapshot(snapshot)

        # 生成 timestamp.json + overview.json 健康检查端点
        self._write_timestamp(snapshot, quality_ok=quality_ok)
        self._write_overview(snapshot, quality_ok=quality_ok)

        total_new = len([c for c in changelog if c['type'] == 'new'])
        total_update = len([c for c in changelog if c['type'] == 'update'])
        self._print_ok(f'合并完成：新增 {total_new}，更新 {total_update}')

        # 归档历史快照
        self._archive_snapshot(snapshot)

        # changelog.html 为静态模板，数据通过 snapshot.json 加载
        # 无需额外生成操作

        # auto-push（质量门禁失败时仅推送 timestamp.json）
        self._auto_push(changelog, partial=not quality_ok)

        return snapshot

    def _merge_single(self, old, new):
        """合并单个实体：新数据覆盖旧数据中的空字段；**身份（id）不参与合并**。

        `id` 必须跳过（CL018 RIG-1）：两个调用点都以 `old` 为身份锚，若允许入站 id 覆盖，
        不同 id 同键命中时主 id 会翻转 ⇒ 引用悬空 + changelog 指向已消失的实体。
        """
        merged = old.copy()
        for key, value in new.items():
            if key in ('id', 'updated_at'):
                continue
            if value is not None and value != '' and value != [] and value != 0:
                merged[key] = value
        return merged

    @staticmethod
    def _best_event_date(entity):
        """实体身上最新的日期（YYYY-MM-DD），取不到返回 ''。"""
        return max([(entity.get(k) or '')[:10] for k in
                    ('last_event_date', 'recent_activity_date', 'last_update_date')] + [''])

    # CL018 RIG-2 / DR-1：事件字段按「组」定新旧锚（逐组判定，不是全局一个 stale 闸）
    #   hot_* / last_event*        ← 锚 last_event_date（该字段缺失时才退到三字段 max）
    #   recent_activity*           ← 锚 recent_activity_date
    #   last_update*               ← 锚 last_update_date
    _MERGE_FIELD_GROUPS = (
        (('hot_score', 'hot_level'), 'last_event_date'),
        (('last_event', 'last_event_url', 'last_event_date'), 'last_event_date'),
        (('recent_activity', 'recent_activity_url', 'recent_activity_date'), 'recent_activity_date'),
        (('last_update', 'last_update_url', 'last_update_date'), 'last_update_date'),
    )

    @classmethod
    def _merge_anchor(cls, entity, anchor_key):
        """取某组的新旧锚；last_event_date 缺失时退到三字段 max（其余组只用自身字段）。"""
        v = (entity.get(anchor_key) or '')[:10]
        if not v and anchor_key == 'last_event_date':
            v = cls._best_event_date(entity)
        return v

    def _merge_single_prefer_newer(self, old, new):
        """名键命中分支的合并：**逐组**判定新旧，入站更旧的那一组不回退（CL018 RIG-2 / DR-1）。

        为什么不能用一个全局 stale 标志：入站只要带一个更新的 `recent_activity_date`，
        就能把更旧的 `last_event*` / `hot_score` 一起写回既有实体（DR-1 实测路径）。
        入站缺锚 ⇒ 保守视为更旧（旧值有锚时）；两组都没有锚时保持 `_merge_single` 的覆盖结果。
        只用于「不同 id、同归一键」的入口合并；同 id 分支保持原语义（OBS-5）。
        """
        merged = self._merge_single(old, new)
        for fields, anchor_key in self._MERGE_FIELD_GROUPS:
            o_anchor = self._merge_anchor(old, anchor_key)
            i_anchor = self._merge_anchor(new, anchor_key)
            if not o_anchor and not i_anchor:
                continue                                  # 无锚可比：沿用覆盖结果
            if not i_anchor or (o_anchor and i_anchor < o_anchor):
                for k in fields:                          # 入站更旧/无锚 ⇒ 整组退回旧值
                    if k in old:
                        merged[k] = old[k]
                    else:
                        merged.pop(k, None)
        return merged

    def _apply_time_decay(self, item):
        """对热度过期的事件进行时间衰减。

        衰减规则:
        - 1 天内: 不减分
        - 2-3 天: 不减分
        - 4-7 天: 每天 -2 分
        - >7 天: 基础 -8 分 + 每天额外 -3 分
        - 下限: 10 分
        - 无日期字段: 跳过衰减
        """
        date_str = item.get('last_event_date') or item.get('recent_activity_date') or item.get('last_update_date') or ''
        if not date_str or len(date_str) < 10:
            return item

        try:
            event_date = datetime.strptime(date_str[:10], '%Y-%m-%d')
            days_old = (datetime.now() - event_date).days
        except (ValueError, TypeError):
            return item

        if days_old <= 3:
            item['hot_level'] = self._score_to_level(item.get('hot_score', 50))
            return item

        score = item.get('hot_score', 50)

        if days_old <= 7:
            decay = (days_old - 3) * 2
        else:
            decay = 8 + (days_old - 7) * 3

        new_score = max(10, score - decay)
        item['hot_score'] = new_score
        item['hot_level'] = self._score_to_level(new_score)
        return item

    @staticmethod
    def _score_to_level(score):
        """将 hot_score 映射为 hot_level 文本。"""
        if score >= 80:
            return '爆热'
        if score >= 60:
            return '高热'
        if score >= 30:
            return '温热'
        if score >= 10:
            return '平稳'
        return '冷淡'

    def _diff_fields(self, old, new):
        """对比两个实体的字段差异，返回变更摘要（保留用于内部 diff）"""
        changes = []
        for key in ['name', 'title', 'hot_score', 'hot_level', 'last_event', 'recent_activity', 'last_update', 'status', 'tier']:
            old_val = old.get(key)
            new_val = new.get(key)
            if old_val != new_val and new_val is not None:
                changes.append(f'{key}: {old_val} → {new_val}')
        return '; '.join(changes[:3]) if changes else ''

    @staticmethod
    def _sanitize_text(text, max_len=200):
        """净化 LLM 输出：HTML 实体转义 + 截断 + 去控制字符"""
        if not text:
            return ''
        text = ''.join(ch for ch in text if ch == '\n' or ch == '\t' or ord(ch) >= 32)
        text = html.escape(text, quote=True)
        if len(text) > max_len:
            text = text[:max_len - 3] + '...'
        return text

    def _format_changelog_summary(self, item, old=None):
        """生成人类可读的 changelog 摘要"""
        event = self._sanitize_text(
            item.get('last_event') or item.get('recent_activity') or
            item.get('last_update') or '')
        parts = [event] if event else []
        score = item.get('hot_score', 0)
        if old:
            old_score = old.get('hot_score', 0)
            if old_score != score:
                delta = score - old_score
                arrow = '↑' if delta > 0 else '↓'
                parts.append(f'热度 {arrow}{abs(delta)} ({old_score}→{score})')
        elif score > 0:
            parts.append(f'热度 {score}')
        return '  |  '.join(parts) if parts else self._sanitize_text(item.get('name', ''))

    def _load_snapshot(self):
        """加载现有快照"""
        if self.snapshot_path.exists():
            with open(self.snapshot_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            'version': '1.0',
            'generated_at': datetime.now().isoformat(),
            'period': '',
            'execution_mode': 'auto',
            'providers': [],
            'people': [],
            'tools': [],
            'llms': [],
            'changelog': [],
            'stats': {},
        }

    def _save_snapshot(self, snapshot):
        """保存快照 (compact 单行写盘, D3/C1 LLM-RADAR-CL002; archive/history/metrics 保持 pretty)"""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._clean_conflict_file(self.snapshot_path)
        with open(self.snapshot_path, 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=None)
        self._print_ok(f'快照已保存: {self.snapshot_path}')

    def _write_timestamp(self, snapshot, quality_ok=True):
        """生成 timestamp.json 健康检查端点（GitHub Pages 直接 serve）"""
        # 收集所有实体中最新的事件日期
        all_ents = []
        for dim in ['providers', 'people', 'tools', 'llms']:
            all_ents.extend(snapshot.get(dim, []))

        last_date = ''
        for item in all_ents:
            for dk in ['last_event_date', 'recent_activity_date', 'last_update_date']:
                d = item.get(dk, '')
                if d and d > last_date:
                    last_date = d

        detail = getattr(self, '_quality_detail', '')
        ts_data = {
            'generated_at': snapshot.get('generated_at', ''),
            'last_news_date': last_date,
            'last_run_at': datetime.now().isoformat(),
            'last_run_status': 'success' if quality_ok else 'failed',
            'last_run_detail': detail,
            'server': 'mac' if platform.system() == 'Darwin' else 'linux',
            'hostname': socket.gethostname(),
            'entity_count': len(all_ents),
            'period': snapshot.get('period', ''),
            'version': '1.0',
        }

        ts_path = self.project_root / 'timestamp.json'
        self._clean_conflict_file(ts_path)
        ts_path.write_text(json.dumps(ts_data, ensure_ascii=False, indent=2))
        status = ts_data['last_run_status']
        self._print_info(f'timestamp.json 已生成: status={status} news={last_date}')

    def _write_overview(self, snapshot, quality_ok=True):
        """生成 overview.json 轻量预览文件（<2KB，页面秒开）"""
        # 各维度计数（单字母 key 压缩体积）
        stats = {}
        for dim, key in [('providers', 'pr'), ('people', 'pe'), ('tools', 'to'),
                          ('llms', 'll'), ('hotspots', 'ho')]:
            stats[key] = len(snapshot.get(dim, []))

        # Top 3 热点（仅标题+日期）
        hotspots = sorted(
            snapshot.get('hotspots', []),
            key=lambda h: (h.get('date', ''), h.get('hot_score', 0)),
            reverse=True
        )[:3]

        overview = {
            'v': 1,
            't': snapshot.get('generated_at', ''),
            'p': snapshot.get('period', ''),
            's': stats,
            'h': [{'d': h.get('date', ''), 't': h.get('title', '')} for h in hotspots],
            'r': 'success' if quality_ok else 'failed',
            'rd': getattr(self, '_quality_detail', ''),
        }

        path = self.project_root / 'overview.json'
        self._clean_conflict_file(path)
        path.write_text(json.dumps(overview, ensure_ascii=False, separators=(',', ':')))
        self._print_info('overview.json 已生成')

    def _archive_snapshot(self, snapshot):
        """归档历史快照"""
        history_dir = self.data_dir / 'history'
        history_dir.mkdir(parents=True, exist_ok=True)
        week_str = datetime.now().strftime('%Y-W%W')
        archive_path = history_dir / f'{week_str}.json'
        with open(archive_path, 'w', encoding='utf-8') as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)
        self._print_info(f'历史快照已归档: {archive_path}')

    def _archive_items(self, dimension, items):
        """归档过期的实体数据到 archive/ 目录"""
        archive_dir = self.data_dir / 'archive'
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive_path = archive_dir / f'{dimension}.json'
        # 追加到已有归档文件
        existing = []
        if archive_path.exists():
            with open(archive_path, 'r', encoding='utf-8') as f:
                existing = json.load(f)
        existing.extend(items)
        # 去重（按 id）
        seen = {}
        for item in existing:
            seen[item.get('id', '')] = item
        with open(archive_path, 'w', encoding='utf-8') as f:
            json.dump(list(seen.values()), f, ensure_ascii=False, indent=2)
        self._print_info(f'{dimension} 归档: {len(items)} 条 → {archive_path}')

    def _write_changelog_html(self, changelog):
        """changelog.html 为静态模板，JS 动态加载 snapshot.json 渲染"""
        pass

    # ===== Agent Loop: Think =====
    def _shared_last_success(self):
        """共享成功时刻（跨机）：仓根 timestamp.json 的 last_run_at（仅 status=success）。

        timestamp.json 是 git 跟踪的 ⇒ `_sync_remote()` 之后本机读到的是「最近一次成功
        （无论哪台机）」；data/metrics.json 被 .gitignore 忽略，只记本机。两台机都跑同一
        采集器（Mac hourly :40 / 云主机定时槽），只靠本机 metrics 节流 ⇒ 互相看不见，
        会在对方刚成功 30 分钟后重复抓取（CL036）。坏文件/缺文件 → None（不节流）。
        """
        try:
            ts = json.loads((self.project_root / 'timestamp.json').read_text(encoding='utf-8'))
        except (OSError, ValueError):
            return None
        if not isinstance(ts, dict) or ts.get('last_run_status') != 'success':
            return None
        try:
            return datetime.fromisoformat(str(ts.get('last_run_at') or ''))
        except (TypeError, ValueError):
            return None

    def _think(self, force=False):
        """采集策略决策：检查过短间隔和连续失败"""
        if force:
            self._print_info('--force 模式: 跳过间隔检查')
            return True

        metrics_path = self.data_dir / 'metrics.json'
        if not metrics_path.exists():
            # 首次运行，允许
            return True

        try:
            metrics = json.loads(metrics_path.read_text())
        except:
            return True

        now = datetime.now()

        # 1. 间隔检查：上次成功 < 最短间隔 则跳过
        #    2026-11-09 修：cron 是整点 :40 触发，上一次成功往往在 :4x ⇒ 实测间隔恒为 5.97h，
        #    旧判据（严格 < 6h）会稳定跳过，实际节拍被拖成 7h（每天少采 3 轮），且文案四舍五入显示
        #    「仅 6.0h，跳过」更误导。改为**分钟粒度 + 容差**：容差内的"差几分钟"按到点处理。
        #    2026-12-19 修（CL036）：data/metrics.json 是 gitignored ⇒ 每台机只记自己的
        #    last_success_time，Mac 与云主机互相看不见 ⇒ 30 分钟内两只机各抓一遍（12-19 实测
        #    10:33 Mac / 11:03 云，同一批稿件重复抓 + 47s LLM 提取）。timestamp.json 是跟踪的、
        #    两机共享（_sync_remote 在 _think 之前已同步），故节流基准 = 两者取新。
        last_dt = None
        last_success = metrics.get('last_success_time')
        if last_success:
            try:
                last_dt = datetime.fromisoformat(last_success)
            except (TypeError, ValueError):
                last_dt = None
        shared_dt = self._shared_last_success()
        if shared_dt is not None and (last_dt is None or shared_dt > last_dt):
            last_dt = shared_dt
        if last_dt is not None:
            minutes_since = (now - last_dt).total_seconds() / 60
            threshold_min = COLLECT_MIN_INTERVAL_HOURS * 60 - COLLECT_INTERVAL_TOLERANCE_MIN
            if minutes_since < threshold_min:
                self._print_info(
                    f'距上次成功采集仅 {minutes_since:.0f} 分钟，跳过'
                    f'（最短间隔 {COLLECT_MIN_INTERVAL_HOURS:.0f}h，容差 {COLLECT_INTERVAL_TOLERANCE_MIN:.0f}min）')
                return False

        # 2. 连续失败检查
        consec_fails = metrics.get('consecutive_fails', 0)
        if consec_fails >= 3:
            self._print_warn(f'连续 {consec_fails} 次失败，本次仍将继续尝试')

        return True

    # ===== Agent Loop: Verify =====
    def _verify(self, entities):
        """质量门禁：检查提取结果的新鲜度和完整性

        2026-08-10 方案D: URL/key_people 检查降级为警告(记入 self._quality_warnings,
        不再阻断 auto-push); 仍阻断的硬指标: 新鲜度、实体数(4 维度全 0)。
        2026-09-02 LLM-RADAR-CL005: 热点数量 <3 从阻断降为 warning, 不再阻断 auto-push。
        """
        issues = []
        warnings = []
        self._quality_warnings = warnings
        if not entities:
            return ['实体提取为空']
        # 1. 计算事件新鲜度
        from statistics import median
        ages = []
        for dim in ['providers', 'people', 'tools', 'llms']:
            for item in entities.get(dim, []):
                d = item.get('last_event_date') or item.get('recent_activity_date') or item.get('last_update_date') or ''
                if d and len(d) >= 10:
                    try:
                        dt = datetime.strptime(d[:10], '%Y-%m-%d')
                        ages.append((datetime.now() - dt).total_seconds() / 3600)
                    except:
                        pass
        if ages:
            median_age = median(ages)
            if median_age > 168:  # 7天
                issues.append(f'事件中位数新鲜度 {median_age:.0f}h > 168h')
        # 2. 实体数检查 (LLM-RADAR-CL005: 实体 0 全源失败仍阻断; 4 实体维度, 排除 hotspots)
        #    场景: LLM 返回全空数组的 dict (truthy, run() L1739 放行) — 防空快照覆盖好数据
        entity_count = sum(len(entities.get(d, [])) for d in ['providers', 'people', 'tools', 'llms'])
        if entity_count == 0:
            issues.append('实体提取为空（4 维度全 0）')
        # 3. 热点数量 (LLM-RADAR-CL005: 阻断 → warning, 不阻断 push; 素材不足常态)
        hotspots = entities.get('hotspots', [])
        if len(hotspots) < 3:
            warnings.append(f'热点仅 {len(hotspots)} 条（未阻断）')
        # 4. URL 质量 (2026-08-10 方案D: 降级为警告, 不再阻断 auto-push)
        url_stats = self._validate_entity_urls(entities)
        if url_stats.get('empty_urls', 0) > 5:
            warnings.append(f'空 URL: {url_stats["empty_urls"]} 条')
        if url_stats.get('truncated_urls', 0) > 0:
            warnings.append(f'截断 URL: {url_stats["truncated_urls"]} 条')
        if url_stats.get('bare_domain_urls', 0) > 2:
            warnings.append(f'裸域名 URL: {url_stats["bare_domain_urls"]} 条')
        # 5. 数据完整性 (2026-08-10 方案D: 降级为警告)
        comp = self._validate_data_completeness(entities)
        if comp.get('key_people_empty_ratio', 0) > 0.5:
            warnings.append(f'key_people 缺失率 {comp["key_people_empty_ratio"]:.0%}')
        # 6. 去重比异常（仅当有存量数据时）
        return issues

    def _validate_entity_urls(self, entities):
        """检查实体 URL 质量：空、截断、裸域名。

        Returns:
            dict with keys: empty_urls, truncated_urls, bare_domain_urls
        """
        empty = 0
        truncated = 0
        bare_domain = 0

        url_keys_by_dim = {
            'providers': 'last_event_url',
            'people': 'recent_activity_url',
            'tools': 'last_update_url',
            'llms': 'last_event_url',
            'hotspots': 'url',
        }

        for dim, url_key in url_keys_by_dim.items():
            for item in entities.get(dim, []):
                url = item.get(url_key, '')
                if not url or not url.strip():
                    empty += 1
                elif '...' in url:
                    truncated += 1
                else:
                    # 检查是否为裸域名（去掉协议后无路径段）
                    stripped = re.sub(r'^https?://', '', url)
                    if '/' not in stripped:
                        bare_domain += 1

        return {
            'empty_urls': empty,
            'truncated_urls': truncated,
            'bare_domain_urls': bare_domain,
        }

    def _validate_data_completeness(self, entities):
        """检查数据完整性：key_people, focus_areas, low confidence。

        Returns:
            dict with keys: key_people_empty_ratio, focus_areas_empty_ratio,
                           low_confidence_count
        """
        providers = entities.get('providers', [])
        total = len(providers)

        kp_empty = sum(1 for p in providers if not p.get('key_people'))
        fa_empty = sum(1 for p in providers if not p.get('focus_areas'))

        low_conf = 0
        for dim in ['providers', 'people', 'tools', 'llms', 'hotspots']:
            for item in entities.get(dim, []):
                if item.get('confidence') == 'low':
                    low_conf += 1

        return {
            'key_people_empty_ratio': kp_empty / total if total > 0 else 0,
            'focus_areas_empty_ratio': fa_empty / total if total > 0 else 0,
            'low_confidence_count': low_conf,
        }

    def _entity_norm_key(self, name):
        """实体名称归一键（CL018）：NFKC → 去括号 → 去全部空白 → 去后缀 → lower。

        步序即语义，**不得调换**（全角后缀必须先被 NFKC 折成半角才能被后缀表剥离）。
        覆盖三类变体：空白（含 NBSP/U+3000/零宽/word-joiner/soft-hyphen）、全半角、大小写。
        **不碰标点**：`GPT-4` 与 `GPT4` 仍是两个键（OBS-1）；但「有空格/无空格」的拼接写法
        （`Llama 3 8B` / `Llama38B`）会并成一键 —— 属已声明的边界（方案 §2.1 RIG-7 / R5）。
        空串返回 ''，调用方必须先判空（空键不参与分组）。
        """
        n = str(name or '')
        n = unicodedata.normalize('NFKC', n)          # 全角 → 半角（（） 已折成 ()、　→ 空格）
        n = re.sub(r'\(.*?\)', '', n)                 # 半角括号及其内容
        n = re.sub(r'（.*?）', '', n)                   # 兜底（非 NFKC 路径下的中文括号）
        n = re.sub(r'[\s\u200b-\u200f\u2060\ufeff\u00ad]+', '', n)   # 全部空白 + 零宽/软连字符
        for suffix in self.NORMALIZE_SUFFIXES:
            if n.endswith(suffix) and len(n) > len(suffix):
                n = n[:-len(suffix)]
        return n.lower()

    # 引用字段 → 目标维度（C1：合并末尾的引用归一 / 重映射共用同一张表）
    _RELATED_DIMS = {'related_providers': 'providers', 'related_people': 'people',
                     'related_tools': 'tools', 'related_llms': 'llms'}

    def _normalize_related_refs(self, snapshot):
        """把 related_* 里的显示名按归一键改写成现存实体 id（C1 2026-12-06）。

        → (fixed, dangling)：
          · 只改写「归一键唯一命中现存实体」的引用（'Claude' → claude、'Mira Murati' → mira-murati）；
          · 归一键冲突（歧义）、已归档、纯噪声一律**原样保留**并计入 dangling ——
            丢弃是有损决策，需要单独立项，不在合并路径里做。
        """
        missing = object()
        valid, index = {}, {}
        for dim in set(self._RELATED_DIMS.values()):
            items = snapshot.get(dim, []) or []
            valid[dim] = {e.get('id') for e in items if e.get('id')}
            idx = {}
            for e in items:
                eid = e.get('id')
                if not eid:
                    continue
                for key in (eid, e.get('name')):
                    if not key:
                        continue
                    k = self._entity_norm_key(key)
                    if not k:
                        continue
                    prev = idx.get(k, missing)
                    idx[k] = eid if prev in (missing, eid) else None   # None = 歧义，不可改写
            index[dim] = idx

        fixed = dangling = 0
        for dim in list(self._RELATED_DIMS.values()) + ['hotspots']:
            for ent in snapshot.get(dim, []) or []:
                for field, target in self._RELATED_DIMS.items():
                    vals = ent.get(field)
                    if not isinstance(vals, list) or not vals:
                        continue
                    out, changed = [], False
                    for v in vals:
                        if v in valid[target]:
                            if v in out:                     # 同一条引用写了两次 ⇒ 收成一条
                                changed = True
                                continue
                            out.append(v)
                            continue
                        hit = index[target].get(self._entity_norm_key(v), missing)
                        if hit is not missing and hit is not None and hit not in out:
                            out.append(hit)
                            changed = True
                            fixed += 1
                        else:
                            out.append(v)
                            dangling += 1
                    if changed:
                        ent[field] = out
        return fixed, dangling

    def _fuzzy_name_dedup(self, items, alias_out=None):
        """对实体列表进行模糊名称去重。

        去重策略（按优先级）：
        1. 已知别名映射（KNOWN_ALIASES）
        2. 归一键相同（`_entity_norm_key`：空白/全半角/大小写变体归一）
        3. 已知后缀剥离后同名

        合并规则：保留先出现的条目 ID（合并不改身份），取最新的事件日期和最高热度分，
        新数据字段覆盖旧数据中的空字段。

        `alias_out`（CL018）：传入 dict 时把「被吞条目的 id → 主 id」写进去，
        供调用方把 `related_*` 引用一起改写；不传则零副作用（既有单参调用行为不变）。
        """
        if len(items) <= 1:
            return items

        def normalize(name):
            """"规范化名称（委托 _entity_norm_key，保持单一真源）"""
            return self._entity_norm_key(name)

        # 第一步：别名映射
        alias_ids = {}
        for item in items:
            name = item.get('name', '')
            if name in self.KNOWN_ALIASES:
                alias_ids[item['id']] = self.KNOWN_ALIASES[name]

        # 第二步：规范化去重
        norms = {}  # normalized_name -> primary item
        order = []  # preserve insertion order

        for item in items:
            item_id = alias_ids.get(item['id'], item['id'])
            name = item.get('name', '')
            norm_name = normalize(name)
            norm_id = normalize(item_id)

            # 尝试匹配：
            # a) 精确同名
            # b) 规范化同名
            # c) 别名映射指向同一个主 ID
            matched = None

            if name in norms:
                matched = norms[name]
            elif norm_name in norms:
                matched = norms[norm_name]
            elif norm_id in norms:
                matched = norms[norm_id]
            else:
                # 查找是否有其他条目规范化后匹配
                for existing_norm, existing_primary in norms.items():
                    if existing_norm == norm_name or existing_norm == norm_id:
                        matched = existing_primary
                        break

            if matched:
                # CL018：记录「被吞 id → 主 id」，供 merge_entities 改写 related_* 引用
                if alias_out is not None and item.get('id') and item['id'] != matched.get('id'):
                    alias_out[item['id']] = matched['id']
                # 合并：保留旧 key_people（非空不覆盖）
                old_kp = matched.get('key_people', [])
                # 先保存需要特殊处理的字段旧值
                old_score = matched.get('hot_score', 0)
                # 合并通用字段（排除 hot_score 和日期字段）
                for key, value in item.items():
                    if key in ('id', 'updated_at', 'hot_score',
                               'last_event_date', 'recent_activity_date', 'last_update_date'):
                        continue
                    if key == 'key_people' and old_kp:
                        continue  # 保留原有的非空 key_people
                    if value is not None and value != '' and value != [] and value != 0:
                        matched[key] = value
                if old_kp:
                    matched['key_people'] = old_kp
                # 取最高热度
                matched['hot_score'] = max(old_score, item.get('hot_score', 0))
                # 取最新日期
                for dk in ['last_event_date', 'recent_activity_date', 'last_update_date']:
                    new_d = item.get(dk, '')
                    cur_d = matched.get(dk, '')
                    if new_d and new_d > (cur_d or ''):
                        matched[dk] = new_d
                matched['hot_level'] = self._score_to_level(matched['hot_score'])
            else:
                if name:                               # 空名不建组（T7：两个无名实体不得互相合并）
                    norms[name] = item
                if norm_name:                          # 空键不建组（T7）
                    norms[norm_name] = item
                if norm_id:
                    norms[norm_id] = item
                order.append(item)

        return order

    # ===== Agent Loop: Observe =====
    def _observe(self, run_result, fetch_results=None, entities=None, snapshot=None):
        """记录运行指标到 metrics.json"""
        metrics_path = self.data_dir / 'metrics.json'
        try:
            metrics = json.loads(metrics_path.read_text()) if metrics_path.exists() else {}
        except:
            metrics = {}

        now = datetime.now()
        now_iso = now.isoformat()

        # 基础指标
        metrics['last_run_time'] = now_iso
        metrics['total_runs'] = metrics.get('total_runs', 0) + 1

        if run_result:
            metrics['last_success_time'] = now_iso
            metrics['consecutive_fails'] = 0
            metrics.pop('last_error', None)          # 成功即清根因留痕
        else:
            metrics['consecutive_fails'] = metrics.get('consecutive_fails', 0) + 1
            # 失败类别留痕（S1）: 让 status / 告警能点出 401 / model / 超时，而不是只有一个连败计数
            metrics['last_error'] = getattr(self, '_last_error', None) or {
                'kind': 'other', 'at': now_iso, 'detail': '未分类失败（无 LLM/抓取错误留痕）'}

        # 源成功率（跳过 ≠ 失败: 降级/无代理被跳过的源既不计数也不改 consecutive_fails）
        if fetch_results:
            source_health = metrics.get('source_health', {})
            success_count = 0
            total = 0
            for key, r in fetch_results.items():
                if key.startswith('_'):
                    continue
                ok = r.get('success') if isinstance(r, dict) else bool(r)
                sh = source_health.setdefault(key, {'consecutive_fails': 0, 'last_result': None})
                if ok is None:                     # 本轮跳过: 只留痕, 不动 last_time（降级冷却以真实尝试计时）
                    sh['last_skipped'] = (r.get('skipped') if isinstance(r, dict) else 'skipped') or 'skipped'
                    sh['last_skipped_time'] = now_iso
                    continue
                total += 1
                if ok:
                    sh['consecutive_fails'] = 0
                    success_count += 1
                else:
                    sh['consecutive_fails'] = sh.get('consecutive_fails', 0) + 1
                sh['last_result'] = 'ok' if ok else 'fail'
                sh.pop('last_skipped', None)       # 本轮真跑过 ⇒ 清掉上一轮的跳过痕迹
                sh.pop('last_skipped_time', None)
                sh['last_time'] = now_iso
            metrics['source_health'] = source_health
            metrics['source_success_rate'] = round(success_count / total, 3) if total else 0

        # 实体统计
        if entities:
            total_ents = sum(len(entities.get(k, [])) for k in ['providers', 'people', 'tools', 'llms'])
            metrics['extracted_entities'] = total_ents

        # 快照统计
        if snapshot and 'stats' in snapshot:
            for k, v in snapshot['stats'].items():
                metrics[f'snapshot_{k}'] = v

        # 数据新鲜度
        if entities:
            from statistics import median
            ages = []
            for dim in ['providers', 'people', 'tools', 'llms']:
                for item in entities.get(dim, []):
                    d = item.get('last_event_date') or item.get('recent_activity_date') or ''
                    if d and len(d) >= 10:
                        try:
                            dt = datetime.strptime(d[:10], '%Y-%m-%d')
                            ages.append((datetime.now() - dt).total_seconds() / 3600)
                        except:
                            pass
            if ages:
                metrics['median_event_age_hours'] = round(median(ages), 1)
                metrics['min_event_age_hours'] = round(min(ages), 1)

        # 保留最近 N 次运行历史
        history = metrics.get('run_history', [])
        # CL021: 失败类别也落进历史行 —— 成功轮的下一次成功会清掉 last_error, 历史行不会被擦掉,
        # 于是「漂移停摆多久」可以从 run_history 聚合出来（additive 键, first_success_today 不读）。
        error_kind = None if run_result else (metrics.get('last_error') or {}).get('kind')
        history.append({
            'time': now_iso,
            'success': bool(run_result),
            'entities': metrics.get('extracted_entities', 0),
            'source_rate': metrics.get('source_success_rate', 0),
            'error_kind': error_kind,
        })
        metrics['run_history'] = history[-30:]  # 保留最近 30 次

        metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2))
        self._print_info(f'指标已记录到 metrics.json')
        self._dispatch_alerts(metrics)

    def _dispatch_alerts(self, metrics):
        """告警分流（CL009）: 跃迁式 + 去重，best-effort —— 发不出去也不改退出码。

        事实源 = 刚写盘的 metrics + 仓根 timestamp.json + 巡检 sidecar `cache/state/x-health.json`，
        因此这里不重新探网。`--json` 模式下人类行走 stderr（§7 契约）。
        """
        try:
            import llm_radar_alert  # scripts/ 已在模块 import 块注入 sys.path
            channel = os.environ.get('LLM_RADAR_ALERT_CHANNEL', 'local')
            res = llm_radar_alert.check(channel=channel, quiet=True, metrics=metrics)
            if res.get('messages'):
                for m in res['messages']:
                    print(f"[alert] {m['title']}: {m['text']}", file=self._log_stream())
        except Exception as e:
            print(f'[alert] 分流跳过（{type(e).__name__}: {e}）', file=self._log_stream())

    # ===== Run =====
    def run(self, source_keys=None, force=False):
        """完整流程：Think → Act → Verify → Observe"""
        self._last_error = None   # 每轮清空，避免上一轮的失败类别串到本轮
        self._run_outcome = 'unknown'
        self._driver_gate_result = None   # 每轮重探: Chrome 会自更新, 漂移状态不能跨轮缓存
        self._print_info('=== LLM Radar 数据采集 ===')
        self._print_info(f'时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}')
        self._print_info(f'数据目录: {self.data_dir}')
        print()

        # [Gate] CL021: 驱动版本漂移 ⇒ 本轮不采集。
        # 落点约束（评审 DR-2）: 必须早于 _sync_remote()（其 git fetch timeout=90 会吃掉 5s 预算）,
        # 且早于 _think() —— 漂移是环境故障, 不该被「本轮本来就不采」掩盖（方案 §7.5）。
        # 键集约束（评审 DR-3）: skip 标记只覆盖本轮 target_keys, 不是全 6 源。
        target_keys = source_keys or list(SOURCES.keys())
        gate = self._driver_gate()
        if gate['blocked']:
            self._print_err(f'chromedriver 版本漂移: {gate["detail"]} ⇒ 本轮不采集（0 次重试）')
            self._print_info('修法: chromedriver-manager upgrade --all'
                             '（或等 ops cron llm-radar-chromedriver-guard ≤1h 自动补齐）')
            # 评审 DR-1: 与 6h 防抖跳过同款 —— 漂移轮也要推「已提交未推送」,
            # 否则上一轮失败留下的 commit 会被无限推迟（漂移期间永远等不到成功轮）。
            self._push_ahead_on_skip()
            # 评审 DR-4: 以下四步是**单一连续块**, 中间不得再调其它 _note_error
            # （否则 run_history[].error_kind 被后一次的 kind 覆盖）。
            self._note_error('driver_version_mismatch', gate['detail'])
            source_results = {k: {'success': None, 'skipped': 'driver_version_mismatch'}
                              for k in target_keys}
            source_results['_source_keys'] = target_keys
            self._observe(False, fetch_results=source_results)
            self._run_outcome = 'driver_blocked'
            return False

        # [Sync] pre-run 同步（fetch + merge --ff-only，分叉本地优先，先清理残留 rebase）
        self._sync_remote()

        # [Think] 采集策略决策
        if not self._think(force=force):
            # 6h 防抖: 本轮不采集。但「已提交未推送」不该跟着压 6h ⇒ 独立推送通道
            # （只推已提交内容, 不产数据; 采集本身仍由下一轮窗口负责）
            self._push_ahead_on_skip()
            self._run_outcome = 'skip'          # 跳过不是故障 ⇒ rc 仍为 0（方案 §7.5）
            return False

        # Step 1: Fetch
        self._print_info('[1/3] 抓取新闻源...')
        fetch_results = self.fetch_all(source_keys)
        # 代理只在 fetch 阶段需要: 本轮自启的立即释放（原本在运行的不动）
        self.release_flclash_if_owned()
        # 构建源级结果字典（用于指标跟踪）: 本轮被跳过的源标 success=None ⇒ 不计失败
        source_results = {}
        successful = {r['source'] for r in fetch_results} if fetch_results else set()
        for k in target_keys:
            reason = self.fetch_skipped.get(k)
            if reason:
                source_results[k] = {'success': None, 'skipped': reason}
            else:
                source_results[k] = {'success': k in successful}
        source_results['_source_keys'] = target_keys  # 调试信息

        if not fetch_results:
            self._print_err('所有新闻源抓取失败')
            self._note_error('fetch', '所有新闻源抓取失败')
            self._observe(False, fetch_results=source_results)
            self._run_outcome = 'fail'
            return False
        print()

        # Step 2: Extract
        self._print_info('[2/3] LLM 提取实体...')
        entities = self.extract_entities(fetch_results)
        if not entities:
            self._print_err('实体提取失败')
            self._observe(False, fetch_results=source_results)
            self._run_outcome = 'fail'
            return False

        # 热点摘要增强（抓原文 → LLM 重写高质量摘要）
        entities['hotspots'] = self._enhance_hotspots(entities.get('hotspots', []))

        # [Verify] 质量门禁
        issues = self._verify(entities)
        quality_ok = len(issues) == 0
        warnings = getattr(self, '_quality_warnings', [])
        if quality_ok:
            self._print_ok('质量门禁通过')
            detail = ' / '.join(warnings) if warnings else ''
            self._quality_detail = detail
            for w in warnings:
                self._print_warn(f'[质量警告] {w}')
        else:
            self._print_err(f'质量门禁未通过: {" / ".join(issues)}')
            self._quality_detail = ' / '.join(issues)
        print()

        # Step 3: Merge
        self._print_info('[3/3] 合并到快照...')
        snapshot = self.merge_entities(entities, quality_ok=quality_ok)
        if not snapshot:
            self._print_err('合并失败')
            self._note_error('merge', '合并快照失败')
            self._observe(False, fetch_results=source_results, entities=entities)
            self._run_outcome = 'fail'
            return False

        # [Observe] 记录本次运行指标
        self._observe(True, fetch_results=source_results, entities=entities, snapshot=snapshot)
        self._run_outcome = 'ok'

        print()
        stats = snapshot.get('stats', {})
        self._print_ok(f'完成！当前数据: {stats.get("total_providers",0)} 厂商 / {stats.get("total_people",0)} 人物 / {stats.get("total_tools",0)} 工具 / {stats.get("total_llms",0)} 模型 / {stats.get("total_hotspots",0)} 热点')
        return True

    # ===== Status (checkpoint 协议) =====
    def _read_json_quiet(self, path):
        """只读 JSON 文件, 任何失败返回 {} (status 全只读, 不抛异常)"""
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            return {}

    def _git_divergence(self):
        """本地 origin/main ref 同步态检测 (不 fetch, 纯只读)。

        返回 (ahead, behind, status); status ∈ ok / pending_push / warning / info。
          ok            双向 0（已同步）
          pending_push  仅本地领先（ahead>0, behind=0）⇒ **正常中间态**（待 auto-push / 主动攒批），
                        不算故障、不升级整体状态 —— 旧实现把它等同分叉, 导致 `lr status` 在
                        「刚 commit 还没推」时恒 warning（2026-11-06 踩过）。
          warning       落后（behind>0）或双向分叉（ahead>0 且 behind>0）
          info          非 git 仓库 / 无本地 ref (rev-list 失败), 不升级整体状态
        """
        ahead_r = self._git_run('rev-list', '--count', 'origin/main..HEAD')
        behind_r = self._git_run('rev-list', '--count', 'HEAD..origin/main')
        if ahead_r.returncode != 0 or behind_r.returncode != 0:
            return None, None, 'info'
        try:
            ahead = int((ahead_r.stdout or '').strip())
            behind = int((behind_r.stdout or '').strip())
        except (ValueError, TypeError):
            return None, None, 'info'
        if ahead == 0 and behind == 0:
            status = 'ok'
        elif behind == 0:
            status = 'pending_push'      # 仅本地领先: 待推, 不是故障
        else:
            status = 'warning'           # 落后 / 双向分叉: 都需要处理
        return ahead, behind, status

    def status(self, json_mode=False, now=None):
        """lr status [--json] — 数据新鲜度 + 质量门禁 + Git 分叉状态 (全只读)。

        数据源 (全部只读, 不触发采集副作用):
          - <project_root>/timestamp.json: last_run_at / last_run_status / entity_count
          - <project_root>/data/metrics.json: 全局 consecutive_fails (run 级, 非 source_health)
            + run_history (当日首采时刻的来源)
          - git rev-list (本地 origin/main ref, 不 fetch)
          - <project_root>/data/snapshot.json: 各维度实体数

        四态评估: ok / warning / critical / info (info 仅用于 checks 附属项)。
        陈旧度按「判定点」口径评估 (staleness_verdict): 当日首采+宽限 / 应到时刻+宽限之前不判,
        超过 CRITICAL_HOURS 例外。`now` 仅测试注入。
        """
        project_root = self.project_root
        ts_path = project_root / 'timestamp.json'
        metrics_path = project_root / 'data' / 'metrics.json'
        snapshot_path = project_root / 'data' / 'snapshot.json'

        ts_data = self._read_json_quiet(ts_path)
        if not isinstance(ts_data, dict):
            ts_data = {}
        metrics = self._read_json_quiet(metrics_path)
        if not isinstance(metrics, dict):
            metrics = {}
        snapshot = self._read_json_quiet(snapshot_path)
        if not isinstance(snapshot, dict):
            snapshot = {}

        now = now or datetime.now()
        last_run_at = ts_data.get('last_run_at', '')
        quality = ts_data.get('last_run_status', '')
        consec_fails = metrics.get('consecutive_fails', 0)

        # 外部依赖健康（S1/S2）: 凭据类是一次性确定的失败, 不能等「连败 3 次」或「陈旧 6.5h」才暴露。
        # 事实源 = metrics.last_error（_observe 写入, 成功即清）, 不在 status 里重新探网。
        raw_err = metrics.get('last_error')
        last_err = raw_err if isinstance(raw_err, dict) else {}
        err_kind = str(last_err.get('kind') or '').strip()
        err_at = str(last_err.get('at') or '')
        err_when = err_at[5:16] if len(err_at) >= 16 else ''
        dep_value, dep_status, dep_reason = 'ok', 'ok', ''
        # 注意: 不要用「本进程 self.api_key 是否为空」判故障 —— `lr status` 由 daily-checker 以
        # 「无 key 的最小 env」调用（key 只在 run 时需要）, 那样会天天假红。事实源只认
        # 最近一轮 run 的留痕（auth_missing 表示那轮真的没读到 key）。
        if err_kind == 'auth_missing':
            dep_value, dep_status = 'no key', 'critical'
            dep_reason = 'DEEPSEEK_API_KEY 未配置（.env 缺失）'
        elif err_kind == 'auth':
            dep_value, dep_status = 'auth fail', 'critical'
            dep_reason = 'DeepSeek 鉴权失败'
        elif err_kind == 'model':
            dep_value, dep_status = 'model fail', 'warning'
            dep_reason = 'DeepSeek 模型不可用'
        elif err_kind == 'quota':
            dep_value, dep_status = 'quota fail', 'warning'
            dep_reason = 'DeepSeek 额度/限流'
        elif err_kind == 'network':
            dep_value, dep_status = 'network fail', 'warning'
            dep_reason = 'DeepSeek 网络不可达'

        # 新鲜度评估（判定点口径）
        age_hours = None
        freshness = 'ok'
        first_ok = first_success_today(now, metrics, ts_data)
        judge_at = staleness_judge_point(now, first_ok)
        judged = True
        if not last_run_at:
            freshness = 'critical'
        else:
            try:
                last_dt = datetime.fromisoformat(last_run_at)
            except (ValueError, TypeError):
                last_dt = None
            if last_dt is None:
                freshness = 'critical'
            else:
                age_hours = max(0.0, (now - last_dt).total_seconds() / 3600)
                freshness, judged, judge_at = staleness_verdict(now, last_dt, first_ok)

        # 质量门禁评估
        quality_status = 'ok' if quality == 'success' else ('warning' if quality == 'failed' else 'info')

        # Git 分叉评估 (本地 ref, 不 fetch)
        ahead, behind, git_status = self._git_divergence()

        # 四态评估: critical > warning > ok
        if not snapshot or freshness == 'critical' or consec_fails >= 3 or dep_status == 'critical':
            status_str, icon = 'critical', '🔴'
        elif (freshness == 'warning' or quality_status == 'warning' or git_status == 'warning'
              or dep_status == 'warning'):
            status_str, icon = 'warning', '🟡'
        else:
            status_str, icon = 'ok', '🟢'

        # message (无 emoji)；外部依赖失效是根因, 排在「陈旧/连败」之前
        display_time = last_run_at[:19].replace('T', ' ') if last_run_at else ''
        if not snapshot:
            message = '快照缺失 (data/snapshot.json)'
        elif not last_run_at:
            message = '数据缺失 (timestamp.json 无 last_run_at)'
        elif dep_status in ('critical', 'warning'):
            message = f'{dep_reason}（{err_when}）' if err_when else dep_reason
        elif age_hours is not None and age_hours > CRITICAL_HOURS:
            message = f'数据过期 {age_hours:.1f}h 前'
        elif consec_fails >= 3:
            message = f'连续失败 {consec_fails} 次'
        elif not judged:
            # 未到判定点: 不当偏旧报（跨夜合盖期间的事实, 见 STALENESS 口径）
            prefix = f'今日首采 {first_ok:%H:%M}' if first_ok is not None else '今日待首采'
            message = f'{prefix}・判定点 {judge_at:%H:%M}・最近 {age_hours:.1f}h 前'
        elif age_hours is not None and age_hours > STALE_HOURS:
            message = f'数据偏旧 {display_time} ({age_hours:.1f}h 前)'
        elif quality_status == 'warning':
            detail = (ts_data.get('last_run_detail') or 'failed')[:80]
            message = f'质量门禁失败: {detail}'
        elif git_status == 'warning':
            message = (f'Git 分叉 {ahead} ahead / {behind} behind' if ahead
                       else f'Git 落后远端 {behind} 笔（待同步）')
        else:
            message = f'数据新鲜 {display_time} ({age_hours:.1f}h 前)' if age_hours is not None else '数据新鲜'

        # 处置出口（daily-checker 2026-12-23 转交）: warning/critical 才加, ok/info 不加;
        # 与 actions[] 里的 run/repair cmd 同源。message 总长仍 ≤300 字符（尾缀 20 字符）。
        if status_str in ('warning', 'critical'):
            message = f'{message} · 处置: {STATUS_RUN_CMD}'

        # checks
        dims = ['providers', 'people', 'tools', 'llms', 'hotspots']
        dim_counts = [0, 0, 0, 0, 0]
        if snapshot:
            dim_counts = [len(snapshot.get(d, [])) for d in dims]
            entity_value = f'{sum(dim_counts)} ({"/".join(str(c) for c in dim_counts)})'
        else:
            entity_value = 'n/a'
        if git_status == 'info':
            git_value, git_check_status = 'n/a', 'info'
        elif git_status == 'pending_push':
            git_value, git_check_status = f'{ahead} ahead / 0 behind（待推）', 'info'
        else:
            git_value, git_check_status = f'{ahead} ahead / {behind} behind', git_status

        # 热点数 (LLM-RADAR-CL005: 仅 checks 附加 warning, 不影响主 status)
        hotspot_count = dim_counts[4] if snapshot else 0
        hotspot_status = 'warning' if hotspot_count < 3 else 'info'
        hotspot_value = f'{hotspot_count} 条' if snapshot else 'n/a'

        # P2 (daily-checker 转交 2026-11-29): X 登录判据只读 profile 凭证,
        # 不探 CDP、不看 Chrome 是否启动 —— 无 Chrome 时 `lr chrome --status` 判不了登录, 当 cp 用会夜里误报。
        x_login_value, x_login_status = _x_login_check(now)
        # B1 (2026-12-06): 驱动一致性 —— 把 CL021 的 fail-fast 判据前置成主动巡检,
        # 不用等下一轮采集失败才发现 Chrome 自更新后驱动没跟上。纯本地 --version, 不起浏览器。
        driver_value, driver_status = _driver_check()

        checks = [
            {'label': '数据日期', 'value': display_time or 'n/a', 'status': freshness},
            {'label': '实体数', 'value': entity_value, 'status': 'info'},
            {'label': '质量门禁', 'value': quality or 'n/a', 'status': quality_status},
            {'label': 'Git 同步', 'value': git_value, 'status': git_check_status},
            {'label': '热点数', 'value': hotspot_value, 'status': hotspot_status},
            # S2: 追加在末尾（既有 5 项的索引语义被 test_status 断言钉住, 勿插队）
            {'label': '外部依赖', 'value': dep_value, 'status': dep_status},
            # P2: 同样只追加末尾（索引 0..5 保持不动）
            {'label': 'X 登录', 'value': x_login_value, 'status': x_login_status},
            # B1: 仍追加末尾（索引 0..6 保持不动）
            {'label': '驱动一致性', 'value': driver_value, 'status': driver_status},
        ]

        actions = [
            {'id': 'run', 'label': '立即采集+推送', 'type': 'shell', 'cmd': STATUS_RUN_CMD},
            {'id': 'push', 'label': '同步推送', 'type': 'shell', 'cmd': 'lr auto-push'},
            {'id': 'repair', 'label': '修复数据更新', 'type': 'shell', 'cmd': STATUS_RUN_CMD},
        ]

        result = {
            'id': 'llm-radar',
            'label': 'LLM Radar 数据更新',
            'status': status_str,
            'icon': icon,
            'message': message,
            'checks': checks,
            'actions': actions,
        }

        if json_mode:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print(f'LLM Radar: {message} | 质量 {quality or "n/a"} | {git_value}')
        return result

    # ===== Selenium Check =====
    def check_selenium(self):
        """检查 Selenium 环境是否满足抓取要求"""
        import subprocess, os, shutil

        print("\n🔍 Selenium 环境检查")
        print("=" * 40)
        all_pass = True

        # 1. Chrome binary
        chrome_path = self._resolve_chrome_binary()
        if chrome_path and os.path.exists(chrome_path):
            r = subprocess.run([chrome_path, "--version"], capture_output=True, text=True, timeout=10)
            chrome_ver = r.stdout.strip() if r.stdout else "unknown"
            print(f"  ✅ Chrome: {chrome_ver}")
        else:
            print(f"  ❌ Chrome: 未找到 ({chrome_path})")
            print(f"     解决方案: 安装 Google Chrome")
            all_pass = False

        # 2. Chromedriver（解析 + 验明正身: 拒绝同名 CLI wrapper, 见 _resolve_chromedriver）
        driver_path = self._resolve_chromedriver()
        if driver_path and os.path.exists(driver_path):
            r = subprocess.run([driver_path, "--version"], capture_output=True, text=True, timeout=5)
            driver_ver = r.stdout.strip() if r.stdout else "unknown"
            print(f"  ✅ ChromeDriver: {driver_ver}")
            print(f"     路径: {driver_path}")
            # Check version match (use regex, not split)
            import re as _re
            chrome_m = _re.search(r"(\d+\.\d+\.\d+\.\d+)", chrome_ver if chrome_ver != "unknown" else "")
            driver_m = _re.search(r"(\d+\.\d+\.\d+\.\d+)", driver_ver if driver_ver != "unknown" else "")
            chrome_num = chrome_m.group(1) if chrome_m else ""
            driver_num = driver_m.group(1) if driver_m else ""
            if chrome_num[:2] != driver_num[:2]:
                print(f"  ❌ Chrome ({chrome_num}) 与 ChromeDriver ({driver_num}) 主版本不匹配")
                print(f"     解决方案（Linux）: sudo yum install -y google-chrome-stable")
                print(f"     或使用 pip install webdriver-manager 自动匹配")
                all_pass = False
            elif chrome_num != driver_num:
                print(f"  ⚠️  版本不完全匹配: Chrome={chrome_num}, Driver={driver_num}（小版本差异，可尝试运行）")
        else:
            print(f"  ❌ ChromeDriver: 未找到")
            print(f"     解决方案: python3 -c \"from webdriver_manager.chrome import ChromeDriverManager; print(ChromeDriverManager().install())\"")
            all_pass = False

        # 3. Selenium import
        try:
            from selenium import webdriver
            from selenium.webdriver.chrome.options import Options
            from selenium.webdriver.chrome.service import Service
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.support import expected_conditions as EC
            print(f"  ✅ Selenium 库: 可用 (webdriver {webdriver.__version__})")
        except ImportError as e:
            print(f"  ❌ Selenium 库: 缺失 ({e})")
            print(f"     解决方案: pip3 install selenium webdriver-manager")
            all_pass = False

        # 4. Actual browser launch test
        if os.path.exists(driver_path):
            try:
                from selenium import webdriver
                from selenium.webdriver.chrome.options import Options
                opts = Options()
                opts.add_argument("--headless=new")
                opts.add_argument("--no-sandbox")
                opts.add_argument("--disable-dev-shm-usage")
                driver = webdriver.Chrome(service=Service(driver_path), options=opts)
                import time
                t1 = time.time()
                driver.get("data:text/html,<h1>Selenium OK</h1>")
                elapsed = time.time() - t1
                driver.quit()
                print(f"  ✅ 浏览器启动测试: 通过 ({elapsed:.1f}s)")
            except Exception as e:
                err = str(e).split("\\n")[0][:80]
                print(f"  ❌ 浏览器启动测试: 失败 ({err})")
                print(f"     解决方案: 检查是否有残留 chromedriver 进程 (pkill -9 -f chromedriver) 后重试")
                all_pass = False

        # Summary
        print("\n" + "=" * 40)
        if all_pass:
            print("✅ Selenium 环境满足要求")
        else:
            print("❌ Selenium 环境不满足要求，请按上述解决方案修复")

    # ===== Sources =====
    def list_sources(self):
        """列出所有新闻源"""
        from prettytable import PrettyTable  # §11.1-2 惰性 import（仅 sources 子命令需要）
        table = PrettyTable()
        table.field_names = ["分类", "名称", "URL"]
        table.align = "l"
        for key, src in SOURCES.items():
            table.add_row([src['category'], src['name'], src['url']])
        print(f'\n📰 新闻源 ({len(SOURCES)} 个)\n')
        print(table)

    def reset_health(self):
        """重置所有源的连续失败计数，恢复降级源"""
        metrics_path = self.data_dir / 'metrics.json'
        if not metrics_path.exists():
            self._print_info('无 metrics.json，无需重置')
            return

        metrics = json.loads(metrics_path.read_text())
        health = metrics.get('source_health', {})
        if not health:
            self._print_info('无 source_health 记录，无需重置')
            return

        for key, sh in health.items():
            old = sh.get('consecutive_fails', 0)
            sh['consecutive_fails'] = 0
            sh['last_result'] = 'reset'
            sh['last_time'] = datetime.now().isoformat()
            self._print_ok(f'{key}: 连续失败 {old} → 0')

        metrics['source_health'] = health
        metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2))
        self._print_ok(f'已重置 {len(health)} 个源的健康状态')

CRON_TAG = '# llm-radar-collector'
RUN_SCRIPT = PROJECT_ROOT / 'llm-radar-run.sh'
CRON_CMD = f'{RUN_SCRIPT} >> {COLLECTOR_LOG} 2>&1'
# 本机(macOS)每小时 + 6h 防抖（错过窗口从"一天"缩到"几小时"）；服务器(Linux 7×24)保持 7/14/21
CRON_SCHEDULE = '0 * * * *' if platform.system() == 'Darwin' else '0 7,14,21 * * *'
CRON_HELP = f'crontab --add [schedule] - 添加定时任务（默认 {CRON_SCHEDULE}）'

def crontab_add(schedule=None):
    """添加定时任务"""
    import subprocess
    sched = schedule or CRON_SCHEDULE
    entry = f'{sched} {CRON_CMD} {CRON_TAG}'
    COLLECTOR_LOG.parent.mkdir(parents=True, exist_ok=True)  # 日志目录随 crontab 安装自建
    # 读取现有 crontab
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    lines = result.stdout.splitlines() if result.returncode == 0 else []
    # 检查是否已存在
    if any(CRON_TAG in line for line in lines):
        print(f'⚠️ 定时任务已存在，使用 crontab --update 更新')
        return
    # 添加注释说明
    if not any(CRON_TAG in line for line in lines):
        lines.append('')
        lines.append('# === LLM Radar 定时采集任务 ===')
        lines.append(f'# 项目目录: {PROJECT_ROOT}')
        lines.append(f'# 依赖: DEEPSEEK_API_KEY 环境变量需在 crontab 文件头设置')
        lines.append(f'# 依赖: conda 环境 llm-radar (Linux) 或 python3 (macOS)')
        lines.append('#')
    lines.append(entry)
    proc = subprocess.run(['crontab', '-'], input='\n'.join(lines) + '\n', text=True)
    if proc.returncode == 0:
        print(f'✅ 定时任务已添加: {sched}')
    else:
        print(f'❌ 添加失败: {proc.stderr}')


def crontab_remove():
    """移除定时任务"""
    import subprocess
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    if result.returncode != 0:
        print('⚠️ 无 crontab 任务')
        return
    lines = [l for l in result.stdout.splitlines() if CRON_TAG not in l]
    proc = subprocess.run(['crontab', '-'], input='\n'.join(lines) + '\n', text=True)
    if proc.returncode == 0:
        print('✅ 定时任务已移除')
    else:
        print(f'❌ 移除失败: {proc.stderr}')


def crontab_list():
    """列出定时任务"""
    import subprocess
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    if result.returncode != 0:
        print('⚠️ 无 crontab 任务')
        return
    for line in result.stdout.splitlines():
        if CRON_TAG in line:
            print(f'  {line}')
    else:
        if not any(CRON_TAG in l for l in result.stdout.splitlines()):
            print('⚠️ 未找到 llm-radar 定时任务')


def crontab_update(schedule=None):
    """更新定时任务"""
    crontab_remove()
    crontab_add(schedule)


def crontab_status():
    """查看定时任务状态"""
    import subprocess
    result = subprocess.run(['crontab', '-l'], capture_output=True, text=True)
    found = any(CRON_TAG in line for line in result.stdout.splitlines()) if result.returncode == 0 else False
    if found:
        print('✅ 定时任务: 已启用')
        # 检查最近日志
        log_path = COLLECTOR_LOG
        if log_path.exists():
            with open(log_path, 'r') as f:
                lines = f.readlines()
            last_lines = lines[-3:] if lines else []
            print(f'📋 最近日志 ({log_path}):')
            for l in last_lines:
                print(f'  {l.rstrip()}')
    else:
        print('⚪ 定时任务: 未启用')


# ===== 调试 Chrome 子指令 (2026-10-21): 手工拉起/检查 chrome-twitter-cdp =====
CHROME_BIN = (os.environ.get('TWITTER_CHROME_BIN')
              or '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
CHROME_LOG = (os.environ.get('TWITTER_CHROME_LOG')
              or os.path.expanduser('~/Library/Logs/llm-radar/twitter-chrome.log'))   # LR-SEC-021: 不再用 /tmp 可预测路径


def _chrome_arg(args, name, default=None):
    """取 `--name VALUE` 的值 (缺省 default)。"""
    if name in args:
        i = args.index(name)
        if i + 1 < len(args):
            return args[i + 1]
    return default


def _chrome_profile_dir(args):
    return Path(_chrome_arg(args, '--profile')
                or os.environ.get('TWITTER_PROFILE_DIR')
                or (Path.home() / 'chrome-twitter-cdp')).expanduser()


def _cdp_ready(port, timeout=0.6):
    """端口层面判就绪 (不依赖 HTTP 解析, 与 cron 的 is_ready 同口径的轻量版)。"""
    try:
        with socket.create_connection(('127.0.0.1', port), timeout=timeout):
            return True
    except OSError:
        return False


# attach 的硬前提: 浏览器里至少有一个 page target。2026-11-10 实测事故 —— Chrome 自更新后以
# `--no-startup-window` 自重启, 绕过 launchd plist 的 URL 参数; KeepAlive 见端口仍在监听不判失败
# ⇒ page 数 0, Selenium attach 报 `unable to discover open page` ⇒ X 采集连续 10 轮失败、
# data/twitter.json 停更 24.9h。兜底动作 = PUT /json/new（Chrome 新版必须 PUT, GET 回 405）。
CDP_PAGE_URL = (os.environ.get('TWITTER_CDP_PAGE_URL') or 'https://x.com/home')


def _cdp_http(port, path, method='GET', timeout=3):
    """CDP HTTP 端点（/json/list、/json/new、/json/close）最小封装（requests 惰性 import）。"""
    import requests
    r = requests.request(method, f'http://127.0.0.1:{port}{path}', timeout=timeout)
    if r.status_code >= 400:
        raise RuntimeError(f'CDP HTTP {r.status_code}: {path[:40]}')
    return r.json() if r.content else None


def _cdp_page_targets(port, timeout=3):
    """page 类型 target 列表；CDP 不可达返回 None（与「0 个页面」区分开）。"""
    try:
        targets = _cdp_http(port, '/json/list', timeout=timeout) or []
    except Exception:
        return None
    return [t for t in targets if t.get('type') == 'page']


def _ensure_page_target(port, url=None, timeout=10, settle=0.4):
    """确保浏览器里至少有一个 page target；返回 (ok, page_count, action)。

    action ∈ reuse / created / cdp_down / failed —— 四个分支都各有钉子（tests/test_chrome_page_target.py）。
    """
    import time as _time   # 模块级 time 在 try 块内（§11.1-2 惰性化），函数内取本地引用避免静态告警

    url = url or CDP_PAGE_URL
    pages = _cdp_page_targets(port)
    if pages is None:
        return False, 0, 'cdp_down'
    if pages:
        return True, len(pages), 'reuse'
    try:
        _cdp_http(port, f'/json/new?{url}', method='PUT', timeout=max(2, timeout))
    except Exception:
        return False, 0, 'failed'
    deadline = _time.time() + timeout
    while _time.time() < deadline:
        pages = _cdp_page_targets(port)
        if pages:
            return True, len(pages), 'created'
        _time.sleep(settle)
    return False, 0, 'failed'


def _recv_exact(sock, n):
    buf = b''
    while len(buf) < n:
        chunk = sock.recv(n - len(buf))
        if not chunk:
            raise OSError('CDP 连接已关闭')
        buf += chunk
    return buf


def _cdp_call(port, method, params=None, timeout=4):
    """最小 CDP 客户端 (requests 取 WS 端点 + stdlib socket 收发一条命令)。

    为什么不用 Selenium: attach 走 chromedriver 时, Selenium Manager 的版本匹配会 stall
    (SKILL 故障排查 #2, 实测可卡数分钟); 且 driver.get_cookies() 只返回**当前页面**域的
    cookie —— 页面停在 about:blank/newtab 时会误判「未登录」。这里用浏览器级
    `Storage.getCookies` 拿全量 cookie, 既快又准, 且不依赖 chromedriver。
    """
    import base64
    import os as _os
    import socket as _socket
    import struct

    try:
        import requests  # §11.1-2 惰性 import（模块级已撤，勿加回）
        info = requests.get(f'http://127.0.0.1:{port}/json/version', timeout=timeout).json()
        ws_url = info['webSocketDebuggerUrl']
    except Exception as e:
        raise RuntimeError(f'CDP 端不可用: {str(e)[:80]}')

    rest = ws_url.split('://', 1)[-1]
    hostport, _, path = rest.partition('/')
    path = '/' + path
    host, _, host_port = hostport.partition(':')
    sock = _socket.create_connection((host, int(host_port or 80)), timeout=timeout)
    try:
        key = base64.b64encode(_os.urandom(16)).decode()
        sock.sendall((f'GET {path} HTTP/1.1\r\nHost: {hostport}\r\n'
                      f'Upgrade: websocket\r\nConnection: Upgrade\r\n'
                      f'Sec-WebSocket-Key: {key}\r\n'
                      f'Sec-WebSocket-Version: 13\r\n\r\n').encode())
        head = b''
        while b'\r\n\r\n' not in head:
            head += sock.recv(4096)
            if len(head) > 65536:
                raise RuntimeError('握手响应过大')
        first_line = head.split(b'\r\n', 1)[0]
        if b' 101 ' not in first_line:
            raise RuntimeError(f'WS 握手失败: {first_line[:60]!r}')

        payload = json.dumps({'id': 1, 'method': method,
                              'params': params or {}}).encode()
        mask = _os.urandom(4)
        header = bytearray([0x81])            # FIN + text
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header += struct.pack('>H', n)
        else:
            header.append(0x80 | 127)
            header += struct.pack('>Q', n)
        header += mask
        sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

        while True:
            b1, b2 = _recv_exact(sock, 2)
            opcode, ln = b1 & 0x0F, b2 & 0x7F
            if ln == 126:
                ln = struct.unpack('>H', _recv_exact(sock, 2))[0]
            elif ln == 127:
                ln = struct.unpack('>Q', _recv_exact(sock, 8))[0]
            data = _recv_exact(sock, ln) if ln else b''
            if opcode == 0x8:
                raise RuntimeError('CDP 关闭了连接')
            if opcode == 0x9:                 # ping → pong
                sock.sendall(bytes([0x8A, 0x80]) + _os.urandom(4))
                continue
            if opcode != 0x1:
                continue
            msg = json.loads(data.decode('utf-8', 'replace'))
            if msg.get('id') == 1:
                if 'error' in msg:
                    raise RuntimeError(str(msg['error'])[:120])
                return msg.get('result', {})
    finally:
        try:
            sock.close()
        except Exception:
            pass


def _chrome_state(port):
    """(CDP 就绪, 已登录, 说明)。已登录判据 = 浏览器级 cookie 里有 auth_token。"""
    if not _cdp_ready(port):
        return False, False, 'CDP 未就绪'
    try:
        res = _cdp_call(port, 'Storage.getCookies', {})
        names = {c.get('name') for c in res.get('cookies', [])}
        return True, 'auth_token' in names, f'{len(names)} 个 cookie'
    except Exception as e:
        return True, False, f'读 cookie 失败: {str(e)[:80]}'


# ===== 凭据判据（CL019 / daily-checker 转交 2026-11-29）=====
# 旧 `--status` 只有一条「CDP 就绪 + 已登录」，且**无 Chrome 时直接判未登录 rc=1** ⇒ 早报天天误报。
# 现拆两个判据: `cdp_ready`(端口/进程) 与 `credential`(profile 内 auth_token 是否存在及写入时间)。
# credential 必须能在 Chrome 未运行时判 —— 读 profile 的 Cookies SQLite（只读副本，不碰登录态）。
CHROME_EPOCH = datetime(1601, 1, 1, tzinfo=timezone.utc)


def _chrome_cookie_db(profile):
    """定位 profile 的 Cookies 数据库（Chrome 96+ 在 Default/Network/ 下，旧版在 Default/）。"""
    p = Path(profile).expanduser()
    for rel in ('Default/Network/Cookies', 'Default/Cookies', 'Network/Cookies', 'Cookies'):
        cand = p / rel
        if cand.exists():
            return cand
    return None


def _chrome_time(us):
    """Chrome 时间戳（1601-01-01 起的微秒）→ UTC datetime；0/空 返回 None。"""
    try:
        if not us:
            return None
        return CHROME_EPOCH + timedelta(microseconds=int(us))
    except (TypeError, ValueError, OverflowError):
        return None


def _iso(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%SZ') if dt else None


def _chrome_credential(profile):
    """读 profile 的 Cookies 数据库判登录凭据（**不需要 Chrome 在跑**）。

    返回 dict(credential, auth_at, auth_expires_at, cookies, detail, source)。
    只读副本（Chrome 运行时会独占锁 DB）；只查 name/host_key/时间列，**永不读 encrypted_value**。
    """
    import shutil
    import sqlite3
    import tempfile

    env = os.environ.get('TWITTER_PROFILE_DIR')
    prof = Path(profile or env or (Path.home() / 'chrome-twitter-cdp')).expanduser()
    out = {'credential': False, 'auth_at': None, 'auth_expires_at': None,
           'cookies': 0, 'detail': '', 'source': 'profile', 'db_readable': False}
    db = _chrome_cookie_db(prof)
    if db is None:
        out['detail'] = f'profile 内无 Cookies 数据库 ({prof})'
        return out
    tmpdir = tempfile.mkdtemp(prefix='lr-cookies-')
    dst = Path(tmpdir) / 'Cookies'
    total = 0
    try:
        shutil.copy2(db, dst)                       # 主库 + WAL/SHM 一起拷，避免读到旧快照
        for suffix in ('-wal', '-shm', '-journal'):   # WAL 或 rollback journal 都要带上，否则读到旧快照
            side = Path(str(db) + suffix)
            if side.exists():
                shutil.copy2(side, Path(str(dst) + suffix))
        con = sqlite3.connect(str(dst))
        try:
            rows = con.execute(
                "SELECT name, host_key, expires_utc, creation_utc FROM cookies "
                "WHERE name IN ('auth_token','ct0','twid')").fetchall()
            total = con.execute("SELECT COUNT(*) FROM cookies").fetchone()[0]
        finally:
            con.close()
        out['db_readable'] = True        # 库能读（哪怕里面没有 auth_token）—— 三态判据的分界线
    except Exception as e:                          # noqa: BLE001  读不到 ≠ 未登录，要显式说明
        out['detail'] = f'读 cookie 失败: {type(e).__name__}: {str(e)[:60]}'
        return out
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    x_rows = [r for r in rows if r[0] == 'auth_token' and 'x.com' in (r[1] or '')]
    out['cookies'] = len(rows)
    out['cookie_total'] = total
    if not x_rows:
        out['detail'] = (f'profile 内无 auth_token（需人工登录；cookie 库共 {total} 条，'
                         f'x 相关凭据 {len(rows)} 条）')
        return out
    _, host, expires_utc, creation_utc = max(x_rows, key=lambda r: r[3] or 0)
    created = _chrome_time(creation_utc)
    expires = _chrome_time(expires_utc)
    now = datetime.now(timezone.utc)
    expired = bool(expires and expires <= now)      # expires_utc=0 = 会话 cookie，按有效处理
    out.update(auth_at=_iso(created), auth_expires_at=_iso(expires),
               credential=not expired, cookies=len(rows))
    if expired:
        out['detail'] = f'auth_token 已过期（{_iso(expires)}）'
    else:
        out['detail'] = f'auth_token 在（{host}）'
    return out


def _x_login_check(now=None):
    """(value, status) —— X 登录判据，**只读 profile 凭证**（auth_token 存在性 + 写入时间）。

    不探 CDP、不看 Chrome 是否启动：`lr chrome --status` 在无 Chrome 时判不了登录态，
    拿它当 checkpoint 会每天夜里误报（daily-checker P2 转交 2026-11-29）。
    status: ok = 已登录 / warning = 未登录 / info = 读不到 profile（未知，不制造告警）。
    """
    try:
        cred = _chrome_credential(None)             # env TWITTER_PROFILE_DIR 或默认 profile
    except Exception:                               # noqa: BLE001  判据自身异常不得打死 status
        return '未知（读不到 profile）', 'info'
    detail = cred.get('detail') or ''
    if not cred.get('credential'):
        if '读 cookie 失败' in detail or '无 Cookies 数据库' in detail:
            return '未知（读不到 profile）', 'info'
        return '未登录', 'warning'
    auth_at = cred.get('auth_at')
    if not auth_at:
        return '已登录 · 凭证时间未知', 'ok'
    try:
        wrote = datetime.strptime(auth_at, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
    except ValueError:
        return '已登录', 'ok'
    ref = now if now is not None else datetime.now()
    ref = ref.astimezone() if ref.tzinfo else ref.astimezone()
    age_h = (ref - wrote.astimezone()).total_seconds() / 3600.0
    age_h = max(age_h, 0.0)                         # 时钟偏移不打出「-0.3h 前」
    if age_h < 1:
        age = f'{age_h * 60:.0f}m 前'
    elif age_h < 48:
        age = f'{age_h:.1f}h 前'
    else:
        age = f'{age_h / 24:.1f}d 前'
    return f'已登录 · 凭证 {age}', 'ok'


def _driver_check():
    """(value, status) —— chromedriver 与 Chrome 主版本一致性（CL021 判据的主动巡检面）。

    只跑 `--version` 探明两侧主版本，不起浏览器、不依赖 CDP；与 `_driver_gate()` 同一候选序，
    因此「`lr run` 会用什么驱动」和「状态页说什么」不会各说一套。
    status: ok = 一致 / warning = 不一致（下一轮采集会被闸门拦下）/ info = 探测不到（不制造告警）。
    """
    try:
        want = LLMRadarCollector._chrome_major_version()
        if want is None:
            return '未知（读不到 Chrome）', 'info'
        path, _source, major = LLMRadarCollector._probe_chromedriver(warn_on_mismatch=False)
        if not path or not major:
            return '未知（找不到驱动）', 'info'
        if major == want:
            return f'一致 {want}', 'ok'
        return f'不一致 Chrome {want} ≠ 驱动 {major}', 'warning'
    except Exception:                               # noqa: BLE001  判据自身异常不得打死 status
        return '未知（探测失败）', 'info'


def _chrome_status(port, profile):
    """`lr chrome --status` 的事实源：两条判据分开算，Chrome 不在也能判凭据（零副作用）。

    契约: login-check-contract v1.0（hermes-manager skills-governance）。
    `logged` 是**双源并集**的三值（profile Cookies 库 ∪ CDP 浏览器级 cookie）：
      任一来路给出 auth_token            ⇒ True
      至少一路读得到、但都没有 auth_token ⇒ False（掉登录，要告警）
      两条来路都读不到（库坏 且 CDP 未就绪/读异常）⇒ None（探测面退化，不参与告警）
    rc 与登录解耦：跑通就 0（含未登录）；两源都用尽才 2。
    """
    ready = _cdp_ready(port)
    pages = _cdp_page_targets(port) if ready else None
    cred = _chrome_credential(profile)
    res = {'cdp_ready': ready, 'port': port, 'page_targets': len(pages) if pages is not None else 0,
           'page_targets_known': pages is not None,
           'credential': cred['credential'], 'auth_at': cred['auth_at'],
           'auth_expires_at': cred['auth_expires_at'], 'cookies': cred['cookies'],
           'detail': cred['detail'], 'profile': str(profile)}
    cdp_readable = False
    if ready:
        # Chrome 在跑时 CDP 是更权威的即时判据（浏览器级 cookie）；与 profile 结论取并集
        try:
            cdp_cookies = _cdp_call(port, 'Storage.getCookies', {})
            names = [c.get('name') for c in cdp_cookies.get('cookies', [])]
            res['cdp_cookie_names'] = len(names)
            cdp_readable = True                 # CDP 给出了结论（有/没有 token 都算「读得到」）
            if 'auth_token' in names and not res['credential']:
                res['credential'] = True
                res['detail'] = 'CDP 侧 auth_token 在（profile 侧未见，可能刚写入）'
                res['source_mismatch'] = True
        except Exception as e:                      # noqa: BLE001  CDP 读不到不推翻 profile 结论
            res['cdp_error'] = f'{type(e).__name__}: {str(e)[:60]}'

    # ---- 契约面（login-check-contract v1.0）：三态 + 四个必带字段 ----
    if res['credential']:
        res['logged'] = True
    elif cred.get('db_readable') or cdp_readable:
        res['logged'] = False                       # 读得到但没 token：这一格才是「掉登录」
    else:
        res['logged'] = None                        # 两源都读不到：判不了，别写成未登录
    res['provider'] = 'x'
    res['kind'] = 'cookie'
    res['checked_at'] = datetime.now().astimezone().isoformat(timespec='seconds')
    res['evidence'] = ('profile 或 CDP 侧存在 auth_token' if res['logged'] is True
                       else 'cookie 源可读但无有效 auth_token' if res['logged'] is False
                       else 'cookie 库与 CDP 均不可读，无法判定')
    return res



def _x_proxy_ensure_disabled():
    """`--no-ensure` / `TWITTER_PROXY_NO_ENSURE=1`: 只探测, 不拉起代理。"""
    return str(os.environ.get('TWITTER_PROXY_NO_ENSURE', '')).strip().lower() in ('1', 'true', 'yes')


def _x_network_gate(ensure=True, probe_timeout=None, retry_timeout=None):
    """访问 x.com 前的网络门: 直连可达就绝不起代理; 不通则按需拉起 FlClash 并复探。

    返回 (ok, 单行文案, res)。判据真源 = scripts/flclash_proxy.py
    （「进程在」与「能通」分开判, 别在此重写探测）。
    """
    if _flclash_ensure_for_url is None:          # import 期中断/加载失败: 不猜, 直接判不可用
        return False, '网络: 探测不可用（flclash_proxy 未加载）', {}
    if retry_timeout is None:                    # 默认给「慢但通」复探预算; 关掉代理时不浪费这一轮
        retry_timeout = _flclash_retry_timeout if ensure else 0
    try:
        res = _flclash_ensure_for_url(ensure=ensure, probe_timeout=probe_timeout,
                                      retry_timeout=retry_timeout)
    except Exception as e:                       # noqa: BLE001  探测异常不得打死 chrome 子命令
        return False, f'网络: 探测异常 ({type(e).__name__}: {str(e)[:80]})', {}
    state = res.get('state')
    probe = res.get('probe') or {}
    cls, cost = probe.get('class'), probe.get('elapsed', 0)
    via = probe.get('via')
    if state == 'direct_ok':
        return True, f'网络: x.com 直连可达 ({cost:.1f}s)', res
    if state == 'proxy_ok':
        where = '经 FlClash' if via == 'proxy' else '直连'
        return True, f'网络: FlClash 已在运行 → {where} 可达 x.com ({res.get("elapsed", 0):.1f}s)', res
    if state == 'proxy_started':
        return True, f'网络: 直连不通 → 已拉起 FlClash ({res.get("elapsed", 0):.1f}s) → x.com 可达', res
    if state == 'ensure_disabled':
        return False, f'网络: x.com 不可达 ({cls}, {cost:.1f}s; 已禁用自动拉起代理)', res
    if state == 'port_closed':
        return False, '网络: x.com 不可达（FlClash 进程在但 7890 不通: 可能代理被暂停或改了端口）', res
    return False, f'网络: x.com 经代理仍不可达 ({cls}, {cost:.1f}s)', res


def _x_probe_only(timeout=3.0):
    """只探测不动环境（`--status` 用: 状态查询必须有零副作用）。"""
    if _flclash_probe_best is None:
        return {'ok': None, 'class': 'probe_error', 'elapsed': 0.0, 'detail': 'flclash_proxy 未加载',
                'via': 'unknown'}
    try:
        # probe_best: 直连不通时再看一眼 7890 —— 否则 `--status` 会把「代理好好的」误报成不可达
        return _flclash_probe_best(timeout=timeout)
    except Exception as e:                       # noqa: BLE001
        return {'ok': None, 'class': 'probe_error', 'elapsed': 0.0, 'detail': str(e)[:80]}


def _cmd_chrome(args):
    """lr chrome — 手工启动/检查 chrome-twitter-cdp 调试 Chrome (人工登录用)。

    默认: 拉起 → 打开 x.com/login → 打印端点后立即返回 (不阻塞, 窗口留在前台便于登录)。
    --wait       轮询 auth_token 直到登录完成或超时 (默认 600s)
    --status     只查状态 (CDP 是否就绪 / 是否已登录), 不启动
    --port N     调试端口 (默认 TWITTER_CDP_PORT 或 9222)
    --profile D  user-data-dir (默认 TWITTER_PROFILE_DIR 或 ~/chrome-twitter-cdp)
    --secondary  摆到副屏小窗 (坐标同 cron: TWITTER_WINDOW_POS/SIZE, 默认 -1900,-297 / 880x1000)
    --timeout N  --wait 的超时秒数
    --no-ensure  只探测 x.com 可达性, 不自动拉起 FlClash（等价 TWITTER_PROXY_NO_ENSURE=1）
    --open       同义别名（默认行为已是幂等「就绪即复用、缺页面补页面」, 加不加都行）
    --json       `--status` 的结构化输出（cdp_ready / credential 两个判据分开给）
    --help, -h   打印本用法后退出, **不起窗**（旧版把 --help 当未知参数 ⇒ 直接拉起浏览器）

    网络门: 起窗前先判 x.com 是否可达; 不通则按需拉起 FlClash 再复探, 仍不通 ⇒ exit 2
    （与「登录超时」的 exit 1 区分, 不再白等 600s）。
    """
    # help 短路: 必须在解析端口/起窗之前（旧版 `--help` 落到未知参数分支 ⇒ 真开了一个窗口）
    if any(a in ('--help', '-h') for a in args) or any(a.upper() == 'HELP' for a in args):
        print_command_usage('chrome')
        print('  --status [--json]  只查状态（cdp_ready 与 credential 分开判，Chrome 不在也能判凭据）')
        return 0

    port = int(_chrome_arg(args, '--port') or os.environ.get('TWITTER_CDP_PORT') or 9222)
    profile = _chrome_profile_dir(args)
    timeout = int(_chrome_arg(args, '--timeout') or 600)
    no_ensure = ('--no-ensure' in args) or _x_proxy_ensure_disabled()

    if '--status' in args:
        res = _chrome_status(port, profile)
        # 网络行只探测（零副作用）: `--status` 不得顺手拉起代理
        # 预算 3s: 实测「直连 timeout 2.0s + 经 FlClash 200 @2.19s」会卡在 2.0s 边界上,
        # 状态页因此自相矛盾地报「不可达」（2026-11-29 实测）。加 1s 让慢链路读数与事实一致。
        probe = _x_probe_only(timeout=3.0)
        res['network'] = {'ok': probe.get('ok'), 'via': probe.get('via'),
                          'class': probe.get('class'),
                          'elapsed': round(probe.get('elapsed') or 0.0, 2)}
        # 契约 v1.0：rc 与登录解耦 —— 跑通就 0（含未登录）；**两源都用尽**才 2；不再返回 1。
        # 无 Chrome 但 cookie 在 = 正常态（早报不该天天误报）；库坏 + CDP 未就绪 = 探测面退化，交 2 给巡检。
        rc = 2 if res['logged'] is None else 0

        if '--json' in args:
            print(json.dumps({'status': 'ok', 'error': '', 'data': res}, ensure_ascii=False))
            return rc

        cdp_line = f'CDP 127.0.0.1:{port}: ' + ('就绪' if res['cdp_ready'] else '未就绪')
        if res['cdp_ready']:
            cdp_line += f"（page target {res['page_targets']}）"
        else:
            cdp_line += '（Chrome 未运行 —— 不影响凭据判据）'
        print(cdp_line)
        if res['logged'] is True:
            bits = []
            if res.get('auth_at'):
                bits.append(f"写入 {res['auth_at']}")
            if res.get('auth_expires_at'):
                bits.append(f"有效至 {res['auth_expires_at']}")
            print(f"凭据: 已登录（auth_token {'；'.join(bits) if bits else '在'}）")
        elif res['logged'] is False:
            print(f"凭据: 未登录 — {res['detail']}")
        else:
            print(f"凭据: 判不了（两源都读不到）— {res['detail']}")
        print(f"契约: logged={res['logged']} · provider={res['provider']} · kind={res['kind']} · checked_at={res['checked_at']}")
        print(f'profile: {profile}')
        if probe.get('ok') and probe.get('via') == 'proxy':
            print(f'网络: 直连不通 → 经 FlClash 可达 ({probe.get("elapsed", 0):.1f}s)')
        elif probe.get('ok'):
            print(f'网络: x.com 直连可达 ({probe.get("elapsed", 0):.1f}s)')
        else:
            print(f'网络: x.com 不可达 ({probe.get("class")}) — 可 `lr chrome` 自动拉起 FlClash')
        if not res['credential']:
            print('提示: `lr chrome --wait` 起窗后人工登录（缺页面会自动补）')
        elif not res['cdp_ready']:
            print('提示: 凭据在但 Chrome 未运行 —— `lr chrome` 起窗后采集会自动 attach')
        return rc

    # 网络门（起窗前）: 直连可达则不碰代理; 不通则拉起 FlClash 后复探
    net_ok, net_line, net_res = _x_network_gate(ensure=not no_ensure)
    print(net_line)
    if not net_ok:
        print('❌ x.com 不可达, 起窗也会停在空白页 ⇒ 不进入登录等待', file=sys.stderr)
        print('   排查: lr chrome --status | python3 scripts/flclash_proxy.py reach --json', file=sys.stderr)
        return 2
    if net_res.get('started'):
        print('   FlClash 由本次命令拉起（未释放）; 用完可 `python3 scripts/flclash_proxy.py release`')

    launched = False
    if _cdp_ready(port):
        print(f'CDP 127.0.0.1:{port} 已就绪 (外部实例), 不重复启动')
    else:
        if not Path(CHROME_BIN).exists():
            print(f'❌ 找不到 Chrome: {CHROME_BIN}', file=sys.stderr)
            return 1
        cmd = [CHROME_BIN, f'--remote-debugging-port={port}',
               f'--user-data-dir={profile}']
        if '--secondary' in args:
            cmd += [f'--window-position={os.environ.get("TWITTER_WINDOW_POS", "-1900,-297")}',
                    f'--window-size={os.environ.get("TWITTER_WINDOW_SIZE", "880,1000")}']
        cmd.append('https://x.com/login')
        Path(CHROME_LOG).parent.mkdir(parents=True, exist_ok=True)
        with open(CHROME_LOG, 'ab') as log:
            subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT,
                             start_new_session=True)
        launched = True
        for _ in range(30):
            if _cdp_ready(port):
                break
            time.sleep(1)
        if not _cdp_ready(port):
            print(f'❌ 30s 内 CDP 未就绪, 见日志 {CHROME_LOG}', file=sys.stderr)
            return 1

    print(f'🧭 调试 Chrome {"已启动" if launched else "已复用"}')
    print(f'   CDP:     http://127.0.0.1:{port}')
    print(f'   profile: {profile}')
    print(f'   日志:    {CHROME_LOG}')

    # page target 兜底（幂等）: attach 只认 page target; Chrome 自更新后可能以 --no-startup-window
    # 自重启 ⇒ 端口在、页面 0 ⇒ chromedriver 报 `unable to discover open page`（2026-11-10 事故）。
    pages_ok, page_n, page_action = _ensure_page_target(port)
    if page_action == 'created':
        print(f'   页面:    已补 1 个 page target（此前 0 个）→ {CDP_PAGE_URL}')
    elif page_action == 'reuse':
        print(f'   页面:    {page_n} 个 page target（复用）')
    else:
        print(f'⚠️ 页面兜底失败 ({page_action}) — attach 会失败', file=sys.stderr)

    print('   下一步:  在窗口登录 x.com → 完成后 `lr chrome --wait` 自动确认; 或 Cmd+Q 退出')

    if not pages_ok:
        return 1
    if '--wait' not in args:
        return 0

    # 进等待前再快速复判（用户可能隔了一段时间才回来）; 仍走同一真源, 不另写探测
    wait_ok, wait_line, _ = _x_network_gate(ensure=not no_ensure, probe_timeout=2.0, retry_timeout=0)
    if wait_line != net_line:
        print(wait_line)
    if not wait_ok:
        print(f'❌ 等待前复判: x.com 仍不可达 ⇒ 不进入 {timeout}s 登录等待', file=sys.stderr)
        return 2

    print(f'⏳ 等待登录 (轮询 auth_token, ≤{timeout}s) …', flush=True)
    deadline = time.time() + timeout
    while time.time() < deadline:
        _, logged, _ = _chrome_state(port)
        if logged:
            print('✅ 已检测到 auth_token, 登录完成')
            return 0
        time.sleep(3)
    print('❌ 超时仍未检测到登录 cookie', file=sys.stderr)
    return 1


# ===== CLI 治理: 分组 help / positional 拦截 (2026-08-23) =====
def _print_header(title):
    """统一 help 段头分隔线（cli-args-reference §8：不手绘 ===，走同一 helper）。"""
    rule = '=' * 60
    print(rule)
    print(title)
    print(rule)


def print_grouped_help():
    """hm-style 分组帮助 (📖 标题 + 【】分类 + 2/10 空格缩进)"""
    _print_header('📖 LLM Radar (llm-radar / lr) 使用说明')
    print('【功能概述】')
    print('  LLM 行业情报采集与数据管理（抓取 → 提取 → 合并 → 推送）')
    print()
    print('【采集执行】')
    print('  run [source] [--force]')
    print('          采集+提取+合并+推送一步完成（默认 6h 节流，--force 绕过）')
    print('  fetch [source]')
    print('          抓取新闻源（默认全部源；Selenium 无头 → requests 降级）')
    print('  merge')
    print('          从 fetch 缓存提取实体并合并到 snapshot')
    print('  sources')
    print('          列出所有新闻源')
    print('  reset-health')
    print('          重置源连续失败计数')
    print('  selenium-check')
    print('          检查 Chrome/ChromeDriver 环境')
    print('  chrome [--open|--wait|--status] [--port N] [--profile DIR] [--secondary] [--no-ensure]'
          '   （--status --json 适用）')
    print('          手工启动/检查调试 Chrome (chrome-twitter-cdp), 人工登录 X 用')
    print('          起窗前先判 x.com 可达, 不通则按需拉起 FlClash; 仍不通 exit 2 不白等')
    print()
    print('【数据管理】')
    print('  status [--json]        （--json 适用: 机器面解析，stdout 纯 JSON）')
    print('          数据新鲜度 + 质量门禁 + Git 分叉状态（checkpoint 协议）')
    print()
    print('【Git 集成】')
    print('  commit [msg]')
    print('          git add + commit（默认 message: manual@llm-radar）')
    print('  auto-push')
    print('          git add + commit + push')
    print()
    print('【配置】')
    print('  config [--json]        （--json 适用: 机器面解析）')
    print('          打印核心配置字段的生效值与来源（env / yaml / 默认），敏感值只报「已设置」')
    print('  配置文档清单（唯一真源 config/llm-radar.yaml，env 覆盖优先）')
    try:
        import lr_config as _cfgdoc                                        # noqa: PLC0415
        for _d in _cfgdoc.config_docs():
            print(f"          · {_d['path']}{'' if _d['exists'] else '（缺失）'} — {_d['note']}")
        _env_names = _cfgdoc.env_key_names()
        print(f"          · .env 键名: {', '.join(_env_names) if _env_names else '（无）'}")
    except Exception:                                                      # noqa: BLE001
        print('          · config/llm-radar.yaml — 运行配置唯一真源')
    print()
    print('【定时任务】')
    print('  ⚠️ 危险 --remove: 先 --list 预览，删了不可撤销')
    print('  crontab --add|--remove|--list|--update|--status [schedule]')
    print(f'          管理定时任务（默认 schedule: {CRON_SCHEDULE}）')
    print('  crontab help')
    print('          定时任务子指令帮助')
    print()
    print('【其他】')
    print('  help')
    print('          显示本帮助')
    print('  prompt')
    print('          列出可用技能（AI 对接，llm-radar prompt <name> 输出全文）')
    print('  <cmd> help')
    print('          各子指令帮助（fetch/run/commit/crontab，禁止当参数执行）')
    print()


def print_command_usage(command):
    """打印单命令用法 (positional help 拦截, exit=0 无副作用)"""
    usages = {
        'fetch': '用法: lr fetch [source]  — 抓取新闻源（默认全部源）',
        'run': '用法: lr run [source] [--force]  — 采集+提取+合并+推送（6h 节流, --force 绕过）',
        'commit': '用法: lr commit [message]  — git add + commit',
        'crontab': ('用法: lr crontab --add|--remove|--list|--update|--status [schedule]'
                    '  ⚠️ 危险 --remove: 先 --list 预览，删了不可撤销'),
        'chrome': '用法: lr chrome [--open] [--wait] [--status [--json]] [--port N] [--profile DIR] '
                  '[--secondary] [--timeout N]  — 起/复用调试 Chrome（缺页面自动补）, 人工登录用',
    }
    print(usages.get(command, f'用法: lr {command}'))


def _cmd_config(args):
    """`lr config [--json]` — 配置真源生效值 + 来源 + 文档清单（敏感值脱敏, 2026-12-16）。"""
    try:
        import lr_config as _c                                          # noqa: PLC0415
    except Exception as e:                                              # noqa: BLE001
        print(f'❌ 配置模块不可用 {type(e).__name__}: {e}')
        return 1
    if '--json' in args:
        import json as _json
        print(_json.dumps({'fields': _c.describe(), 'docs': _c.config_docs(),
                           'config_path': str(_c.CONFIG_PATH)}, ensure_ascii=False, indent=2))
    else:
        print(_c.render_text())
    return 0


def _silent_collector():
    """实例化 LLMRadarCollector 并抑制构造期日志 (status --json 需要纯 JSON stdout)"""
    import io
    old = sys.stdout
    sys.stdout = io.StringIO()
    try:
        return LLMRadarCollector()
    finally:
        sys.stdout = old


def _cmd_prompt(args):
    """llm-radar prompt — 输出 skills/ 使用说明 (AI 对接, 参考 hs _cmd_prompt)。

    行为矩阵 (D3 1C): 无参列表 / <name> 全文 / --brief / --json 信封 /
    不存在报错+可用列表+exit 1 / --json 错误信封 / 目录缺失空 报错 exit 1。
    """
    json_mode = '--json' in args
    brief = '--brief' in args
    skill_name = next((a for a in args if not a.startswith('-')), None)

    if not SKILLS_DIR.is_dir():
        if json_mode:
            print(json.dumps({'status': 'error', 'data': None,
                              'error': 'skills/ 目录不存在'}, ensure_ascii=False))
        else:
            print('❌ skills/ 目录不存在', file=sys.stderr)
        sys.exit(1)

    def _skill_desc(smd):
        try:
            for _line in open(smd, encoding='utf-8'):
                if _line.startswith('description:'):
                    return _line.split(':', 1)[1].strip()
        except Exception:
            pass
        return ''

    skills = []
    for d in sorted(SKILLS_DIR.iterdir()):
        if d.is_dir():
            smd = d / 'SKILL.md'
            if smd.exists():
                skills.append({'name': d.name, 'path': smd, 'dir': d})

    if not skills:
        if json_mode:
            print(json.dumps({'status': 'error', 'data': None,
                              'error': '无可用 skill'}, ensure_ascii=False))
        else:
            print('❌ 无可用 skill', file=sys.stderr)
        sys.exit(1)

    # 无参: 列出所有
    if not skill_name:
        if json_mode:
            print(json.dumps({'status': 'ok', 'error': '', 'data': [
                {'name': s['name'],
                 'description': _skill_desc(s['path']),
                 'references': [r.name for r in s['dir'].glob('references/*.md')]}
                for s in skills]}, ensure_ascii=False, indent=2))
            return
        print('可用 skills:\n')
        for s in skills:
            desc = _skill_desc(s['path'])
            refs = [r.name for r in s['dir'].glob('references/*.md')]
            print(f"  {s['name']}")
            if desc:
                print(f"    {desc}")
            if refs:
                print(f"    references: {', '.join(refs)}")
            print(f"    用法: llm-radar prompt {s['name']}")
            print()
        return

    # 带参: 查找 skill
    target = next((s for s in skills if s['name'] == skill_name), None)
    if not target:
        if json_mode:
            print(json.dumps({'status': 'error', 'data': None,
                              'error': f"skill '{skill_name}' 不存在"},
                             ensure_ascii=False, indent=2))
            sys.exit(1)
        print(f"❌ skill '{skill_name}' 不存在", file=sys.stderr)
        print(f"可用: {', '.join(s['name'] for s in skills)}")
        sys.exit(1)

    content_text = target['path'].read_text(encoding='utf-8')

    if json_mode:
        refs = sorted(target['dir'].glob('references/*.md'))
        print(json.dumps({'status': 'ok', 'error': '', 'data': {
            'name': target['name'],
            'content': content_text,
            'references': {r.stem: r.read_text(encoding='utf-8') for r in refs},
        }}, ensure_ascii=False, indent=2))
        return

    if brief:
        lines = content_text.split('\n')
        desc = next((l.split(':', 1)[1].strip() for l in lines
                     if l.startswith('description:')), '')
        headings = [re.sub(r'^#{2,3}\s+', '', l) for l in lines
                    if re.match(r'^#{2,3} ', l)]
        refs = [r.name for r in target['dir'].glob('references/*.md')]
        if desc:
            print(desc)
            print()
        if headings:
            print('章节:')
            for h in headings:
                print(f"  {h}")
            print()
        if refs:
            print(f"references: {', '.join(refs)}")
        return

    # 全文
    print(content_text)
    refs = sorted(target['dir'].glob('references/*.md'))
    if refs:
        print('\n---\n')
        for r in refs:
            print(f'## {r.stem}')
            print(r.read_text(encoding='utf-8'))
            print()


def _load_dotenv(env_path=None):
    """把项目 .env 读进 os.environ（幂等、不覆盖既有值）。返回是否读到了文件。

    为什么下沉到进程内（GOV-1 收口）: wrapper 是 gitignored 生成物, `install.py --force`
    重生成会丢掉手工补的 `.env` 段 ⇒ `lr run` 报「DEEPSEEK_API_KEY 未配置」, 与「key 失效」
    形似但根因完全不同（2026-11-04 踩过）。cron 走 llm-radar-run.sh 有 `source .env`,
    交互入口没有。在 main() 入口统一加载后, wrapper 那段降级为冗余保险, 不再是唯一依赖。
    """
    # 用 PROJECT_ROOT 拼接: 绝对路径右操作数会整体替换（pathlib 语义）, 无需显式 Path()
    path = PROJECT_ROOT / (env_path if env_path else '.env')
    try:
        raw_lines = path.read_text(encoding='utf-8').splitlines()
    except Exception:                       # 文件缺失/不可读: 保持既有 env 不变
        return False
    for raw in raw_lines:
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        if line.startswith('export '):
            line = line[len('export '):].lstrip()
        key, _, value = line.partition('=')
        key = key.strip()
        if not key or key in os.environ:     # 已有 env 优先（cron / wrapper / 调用方）
            continue
        os.environ[key] = value.strip().strip('"').strip("'")
    return True


def main():
    """主函数"""
    # GOV-1: 任何入口都先加载项目 .env（不覆盖既有 env）, 不再依赖 wrapper 的手工补丁段
    _load_dotenv()

    if len(sys.argv) < 2:
        print_grouped_help()
        sys.exit(0)

    command = sys.argv[1]
    args = sys.argv[2:]

    # positional help 拦截: 带参子命令 (fetch/run/commit/crontab) 的 HELP 禁止当参数执行
    # 全 args 扫描 (LR-SEC-011): 防 `run --force help` / `fetch qbitai help` 绕过首位检查
    if command in ('fetch', 'run', 'commit', 'crontab', 'chrome') and any(
        a.upper() == 'HELP' for a in args
    ):
        print_command_usage(command)
        sys.exit(0)

    # help 无需实例化 collector (避免构造期 API key 日志噪音)
    if command == 'help':
        print_grouped_help()
        sys.exit(0)

    # prompt 只读供给 skills/ (AI 对接; 与 help 同先例, 不实例化 collector, 无 API key 日志)
    if command == 'prompt':
        _cmd_prompt(args)
        sys.exit(0)

    # config: 配置真源生效值 + 文档清单（只读; 不实例化 collector, 不触发 API key 日志）
    if command == 'config':
        sys.exit(_cmd_config(args))

    # chrome: 手工启动/检查调试 Chrome (人工登录用) — 不需要 collector / API key
    if command == 'chrome':
        sys.exit(_cmd_chrome(args))

    # status 是只读查询: 抑制构造期日志, 保持输出纯净 (--json 纯 JSON / 文本单行摘要)
    if command == 'status':
        collector = _silent_collector()
    else:
        collector = LLMRadarCollector()

    if command == 'fetch':
        source_keys = args if args else None
        collector.fetch_all(source_keys)
        collector.release_flclash_if_owned()   # 代理只在抓取阶段需要（本轮自启的立即释放）
        # CL021 §7.5: 驱动漂移 ⇒ rc=2。其余结局保持既有 rc 0（不把 fetch 的对外语义扩大变更）。
        if (collector._driver_gate_result or {}).get('blocked'):
            sys.exit(2)

    elif command == 'merge':
        # 从缓存读取上次 fetch 结果
        if collector.fetch_cache_path.exists():
            with open(collector.fetch_cache_path, 'r', encoding='utf-8') as f:
                cache = json.load(f)
            entities = collector.extract_entities(cache.get('sources', []))
            collector.merge_entities(entities)
        else:
            collector._print_err('无 fetch 缓存，请先执行 fetch')

    elif command == 'run':
        # pre-run 同步已由 run() 内部 _sync_remote() 处理
        force = '--force' in args
        source_keys = [a for a in args if a != '--force'] or None
        ok = collector.run(source_keys, force=force)
        # CL021 §7.5 rc 语义: 成功 / 6h 防抖跳过 ⇒ 0（跳过不是故障）; 驱动漂移 ⇒ 2; 其它全源失败 ⇒ 1。
        # 旧实现丢弃 run() 返回值 ⇒ 全源失败也 rc=0（2026-11-29 事故的可观测性缺口）。
        outcome = getattr(collector, '_run_outcome', 'fail')
        sys.exit(0 if (ok or outcome == 'skip') else (2 if outcome == 'driver_blocked' else 1))

    elif command == 'selenium-check':
        collector.check_selenium()

    elif command == 'sources':
        collector.list_sources()

    elif command == 'reset-health':
        collector.reset_health()

    elif command == 'status':
        collector.status(json_mode='--json' in args)

    elif command == 'crontab':
        if not args or args[0] == '--status':
            crontab_status()
        elif args[0] == '--add':
            crontab_add(args[1] if len(args) > 1 else None)
        elif args[0] == '--remove':
            crontab_remove()
        elif args[0] == '--list':
            crontab_list()
        elif args[0] == '--update':
            crontab_update(args[1] if len(args) > 1 else None)
        else:
            print('Usage: crontab --add|--remove|--list|--update|--status [schedule]'
                  '  ⚠️ 危险 --remove: 先 --list 预览，删了不可撤销')

    elif command == 'commit':
        msg = ' '.join(args) if args else f'manual@llm-radar: update data ({datetime.now().strftime("%Y-%m-%d %H:%M")})'
        try:
            subprocess.run(['git', 'add', '-A'], cwd=PROJECT_ROOT, check=True, capture_output=True)
            r = subprocess.run(['git', 'commit', '-m', msg], cwd=PROJECT_ROOT, capture_output=True, text=True)
            if r.returncode == 0:
                print(f'✅ commit 完成: {msg}')
            else:
                print(f'ℹ️ {r.stderr.strip()}')
        except Exception as e:
            print(f'❌ commit 失败: {e}')

    elif command == 'auto-push':
        try:
            paths = _auto_push_paths()
            subprocess.run(['git', 'add', '--'] + paths, cwd=PROJECT_ROOT, check=True, capture_output=True)
            msg = f'manual@llm-radar: auto push ({datetime.now().strftime("%Y-%m-%d %H:%M")})'
            subprocess.run(['git', 'commit', '-m', msg, '--'] + paths, cwd=PROJECT_ROOT, capture_output=True)
            subprocess.run(['git', 'push'], cwd=PROJECT_ROOT, check=True, capture_output=True)
            print(f'✅ auto-push 完成（仅数据产物: {", ".join(paths)}）')
        except subprocess.CalledProcessError as e:
            print(f'ℹ️ auto-push 跳过: {e.stderr.decode()[:200] if e.stderr else str(e)}')

    else:
        collector._print_err(f'未知命令: {command}')
        sys.exit(1)


if __name__ == '__main__':
    # 唯一捕获点 (§11.1-1)：Ctrl-C 一律交 cli_interrupt 收口（三行提示 + exit 130，§11.2）；
    # 其它异常保留原「❌ 错误」单行收口（KeyboardInterrupt 是 BaseException，不会被下面吞掉）。
    from cli_interrupt import emit

    try:
        sys.exit(main())
    except KeyboardInterrupt:
        emit('lr', sys.argv)
    except Exception as e:
        print(f'\n❌ 错误: {e}')
        sys.exit(1)
