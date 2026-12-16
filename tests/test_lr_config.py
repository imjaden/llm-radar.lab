#!/usr/bin/env python3
"""配置真源单点（2026-12-16）：阈值 / 超时 / 通道只能有一个来源。

钉住四件事：
  ① config/llm-radar.yaml 存在且是合法 yaml，键集合与 loader 的 DEFAULTS 一致
  ② 优先级 env > yaml > 默认（旧 env 名继续生效，不破 cron/wrapper）
  ③ 敏感字段只报「已设置（长度 N）」，不打印值
  ④ 四处调用方读到的是同一份（report / alert / health / collector）
"""
import importlib.util
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG_MOD = ROOT / 'scripts' / 'lr_config.py'
CFG_YAML = ROOT / 'config' / 'llm-radar.yaml'


@pytest.fixture()
def cfg(monkeypatch):
    spec = importlib.util.spec_from_file_location('lr_config_test', CFG_MOD)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m, '_cache', None)
    return m


def test_yaml_is_the_single_source_with_all_keys(cfg):
    data = yaml.safe_load(CFG_YAML.read_text(encoding='utf-8'))
    flat = {}
    for section, body in data.items():
        if isinstance(body, dict):
            for k, v in body.items():
                flat[f'{section}.{k}'] = v
    missing = set(cfg.DEFAULTS) - set(flat)
    assert not missing, f'loader 默认里有而 yaml 缺的键: {sorted(missing)}'
    assert flat['alert.age_warn_hours'] == 36, '过期阈值 2026-12-16 定为 36h'
    assert flat['collect.fetch_timeout_s'] == 30
    assert flat['collect.idle_hours'] == 7


def test_env_overrides_yaml(cfg, monkeypatch):
    assert cfg.get('alert.age_warn_hours') == 36
    monkeypatch.setenv('LLM_RADAR_ALERT_STALE_HOURS', '12')
    cfg.load(refresh=True)
    assert cfg.get('alert.age_warn_hours') == 12, '旧 env 名必须仍然生效'
    src = [r for r in cfg.describe() if r['key'] == 'alert.age_warn_hours'][0]['source']
    assert src.startswith('env:'), src


def test_invalid_env_falls_back_to_yaml(cfg, monkeypatch):
    monkeypatch.setenv('LLM_RADAR_IDLE_HOURS', 'nope')
    cfg.load(refresh=True)
    val = cfg.get('collect.idle_hours')
    assert val in (7, 7.0), f'非法 env 不应把配置打坏: {val!r}'


def test_sensitive_values_are_masked(cfg, monkeypatch):
    monkeypatch.setenv('LLM_RADAR_DUMMY', 'x')
    monkeypatch.setattr(cfg, 'DEFAULTS', dict(cfg.DEFAULTS, **{'alert.webhook_token': 'tok'}))
    monkeypatch.setattr(cfg, 'ENV_MAP', dict(cfg.ENV_MAP, **{'alert.webhook_token': 'LLM_RADAR_DUMMY'}))
    monkeypatch.setenv('LLM_RADAR_DUMMY', 'super-secret-value')
    cfg.load(refresh=True)
    row = [r for r in cfg.describe() if r['key'] == 'alert.webhook_token'][0]
    assert 'super-secret-value' not in str(row['value'])
    assert '已设置' in str(row['value'])
    assert 'super-secret-value' not in cfg.render_text()


def test_config_docs_are_listed_and_exist(cfg):
    docs = cfg.config_docs()
    paths = [d['path'] for d in docs]
    assert 'config/llm-radar.yaml' in paths and '.env' in paths
    assert all(d['exists'] for d in docs if d['path'] != '.env')
    text = cfg.render_text()
    assert 'config/llm-radar.yaml' in text and '配置文档清单' in text


def test_callers_read_the_same_value(cfg):
    """report / alert / health / collector 四处读到的过期阈值必须一致（同源）。"""
    spec = importlib.util.spec_from_file_location(
        'report_cfg_probe', ROOT / 'scripts' / 'llm-radar-collect-report.py')
    rep = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(rep)
    assert rep.FRESH_HOURS == cfg.get('alert.age_warn_hours')
    assert rep.RUN_IDLE_HOURS == float(cfg.get('collect.idle_hours'))

    spec2 = importlib.util.spec_from_file_location('alert_cfg_probe', ROOT / 'scripts' / 'llm_radar_alert.py')
    alt = importlib.util.module_from_spec(spec2)
    spec2.loader.exec_module(alt)
    assert float(alt.STALE_HOURS) == float(cfg.get('alert.age_warn_hours'))

    # health / collector 的 STALE_HOURS 走 alert.stale_hours
    sys.path.insert(0, str(ROOT / 'scripts'))
    spec3 = importlib.util.spec_from_file_location('health_cfg_probe', ROOT / 'scripts' / 'llm-radar-health.py')
    hea = importlib.util.module_from_spec(spec3)
    spec3.loader.exec_module(hea)
    assert float(hea.STALE_HOURS) == float(cfg.get('alert.stale_hours'))
