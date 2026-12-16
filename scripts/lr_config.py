#!/usr/bin/env python3
"""配置真源 loader：`config/llm-radar.yaml` 是唯一真源，env 可覆盖。

优先级：**env > yaml > 代码内置默认**
  · 决定「生效值」的地方只有这一处，改阈值不再需要四处改常量
  · 旧环境变量名（LLM_RADAR_STALE_HOURS / LLM_RADAR_ALERT_STALE_HOURS …）继续识别，
    不破坏 cron / wrapper 已有写法 —— 映射表见 ENV_MAP

敏感字段：键名含 KEY / TOKEN / SECRET / WEBHOOK / PASSWORD 时只报「已设置（长度 N）」，不打印值。

用法：
  from lr_config import get
  FRESH_HOURS = float(get('alert.age_warn_hours'))

CLI：
  python3 scripts/lr_config.py [--json]
"""
import json
import os
import sys
from pathlib import Path

REPO = Path(os.environ.get('LLM_RADAR_REPO') or Path(__file__).resolve().parents[1])
CONFIG_PATH = REPO / 'config' / 'llm-radar.yaml'

# 代码内置默认（yaml 缺失 / 解析失败时的兜底；与 yaml 保持同值）
DEFAULTS = {
    'collect.interval_hours': 6,
    'collect.idle_hours': 7,
    'collect.fetch_timeout_s': 30,
    'alert.age_warn_hours': 36,
    'alert.stale_hours': 12,
    'alert.channel': 'local',
    'chrome.port': 9222,
}

# env 覆盖（旧名兼容）
ENV_MAP = {
    'collect.interval_hours': 'LLM_RADAR_MIN_INTERVAL_HOURS',
    'collect.idle_hours': 'LLM_RADAR_IDLE_HOURS',
    'collect.fetch_timeout_s': 'LLM_RADAR_FETCH_TIMEOUT_S',
    'alert.age_warn_hours': 'LLM_RADAR_ALERT_STALE_HOURS',
    'alert.stale_hours': 'LLM_RADAR_STALE_HOURS',
    'alert.channel': 'LLM_RADAR_ALERT_CHANNEL',
    'chrome.port': 'TWITTER_CDP_PORT',
}

SENSITIVE_HINTS = ('KEY', 'TOKEN', 'SECRET', 'WEBHOOK', 'PASSWORD')

# `lr help` 里要打印的配置文档清单（存在性由 lr config 校验）
CONFIG_DOCS = [
    ('config/llm-radar.yaml', '运行配置唯一真源（阈值 / 超时 / 通道）'),
    ('.env', '本机凭据（只列键名，不打印值）'),
    ('documents/ops/collect-report-notify-v1.0-20261023.md', '告警阈值与根因口径（§8 v1.2）'),
    ('documents/ops/cl151-ensure-proxy-v1.0-20261024.md', '代理（FlClash）口径'),
]

_cache = None


def _flatten(d, prefix=''):
    out = {}
    for k, v in (d or {}).items():
        key = f'{prefix}.{k}' if prefix else str(k)
        if isinstance(v, dict):
            out.update(_flatten(v, key))
        else:
            out[key] = v
    return out


def _read_yaml():
    """读 yaml 并扁平化；缺失/无 yaml 库 ⇒ 返回 {}（走默认，不炸）。"""
    try:
        import yaml                                            # noqa: PLC0415
        data = yaml.safe_load(CONFIG_PATH.read_text(encoding='utf-8')) or {}
        return _flatten(data)
    except Exception:                                          # noqa: BLE001
        return {}


_MISSING = object()


def _coerce(key, raw):
    """按默认值类型转换（int/float/str）；转不了 ⇒ 返回 _MISSING（调用方回落上一层，不把配置打坏）。"""
    base = DEFAULTS.get(key)
    try:
        if isinstance(raw, bool):                 # yaml 里写了 true/false 就别当数字
            return raw if isinstance(base, bool) else _MISSING
        if isinstance(base, bool):
            return str(raw).lower() in ('1', 'true', 'yes')
        if isinstance(base, int):
            return int(float(str(raw).strip()))
        if isinstance(base, float):
            return float(str(raw).strip())
        if isinstance(base, str):
            return str(raw)
    except (TypeError, ValueError):
        return _MISSING
    return _MISSING


def load(refresh=False):
    """→ {dotted_key: value}（已合并 env / yaml / 默认）。"""
    global _cache
    if _cache is not None and not refresh:
        return _cache
    yml = _read_yaml()
    merged = {}
    for key, default in DEFAULTS.items():
        val = _coerce(key, yml.get(key, default))
        if val is _MISSING:
            val = default
        env_name = ENV_MAP.get(key)
        raw_env = os.environ.get(env_name) if env_name else None
        if raw_env not in (None, ''):
            coerced = _coerce(key, raw_env)
            if coerced is not _MISSING:          # 非法 env 回落 yaml/默认，不打坏配置
                val = coerced
        merged[key] = val
    _cache = merged
    return merged


def get(key, default=None):
    """读单个生效值（key 形如 'alert.age_warn_hours'）。"""
    return load().get(key, DEFAULTS.get(key, default))


def _source(key):
    env_name = ENV_MAP.get(key)
    if env_name and os.environ.get(env_name) not in (None, ''):
        return f'env:{env_name}'
    yml = _read_yaml()
    if key in yml:
        return f'yaml:{CONFIG_PATH.relative_to(REPO)}'
    return 'default'


def _mask(key, value):
    if any(h in key.upper() for h in SENSITIVE_HINTS):
        s = '' if value in (None, '') else str(value)
        return f'已设置（长度 {len(s)}）' if s else '未设置'
    return value


def describe():
    """→ [{key, value, source}]（敏感字段已脱敏），供 `lr config` 打印。"""
    vals = load()
    return [{'key': k, 'value': _mask(k, vals[k]), 'source': _source(k)} for k in DEFAULTS]


def env_key_names():
    """`.env` 里出现的键名（只名字，不读值）。"""
    out = []
    try:
        for raw in (REPO / '.env').read_text(encoding='utf-8').splitlines():
            line = raw.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            name = line.split('=', 1)[0].strip()
            if name.startswith('export '):
                name = name[len('export '):].strip()
            if name:
                out.append(name)
    except OSError:
        pass
    return sorted(set(out))


def config_docs():
    """→ [{path, note, exists}]（`lr help` 与 `lr config` 共用）。"""
    return [{'path': p, 'note': n, 'exists': (REPO / p).exists()} for p, n in CONFIG_DOCS]


def render_text():
    """人读面：核心字段 + 来源 + 配置文档清单。"""
    lines = ['⚙️ LLM Radar 配置（env > yaml > 默认）', '-' * 52]
    for row in describe():
        lines.append(f"  {row['key']:<24} {str(row['value']):<12} [{row['source']}]")
    lines.append('')
    lines.append('配置文档清单：')
    for doc in config_docs():
        flag = '' if doc['exists'] else '（缺失）'
        lines.append(f"  · {doc['path']}{flag} — {doc['note']}")
    keys = env_key_names()
    lines.append(f"  · .env 键名: {', '.join(keys) if keys else '（无）'}")
    return '\n'.join(lines)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--json' in argv:
        print(json.dumps({'fields': describe(), 'docs': config_docs(),
                          'config_path': str(CONFIG_PATH)}, ensure_ascii=False, indent=2))
    else:
        print(render_text())
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        try:
            from cli_interrupt import emit                            # noqa: PLC0415
            emit('python3 scripts/lr_config.py', sys.argv)
        except Exception:                                             # noqa: BLE001
            sys.exit(130)
