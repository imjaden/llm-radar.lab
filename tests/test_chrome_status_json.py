#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CL019 —— `lr chrome --status` 的两条判据必须分开，且**无 Chrome 也能判凭据**。

转交背景（daily-checker 2026-11-29）：`lr chrome --status` 只有一条「CDP 就绪 + 已登录」，
且无 Chrome 时直接判「未登录」rc=1 ⇒ 早报天天误报。契约：
  · `cdp_ready`（端口/进程）与 `credential`（profile 内 auth_token 是否存在及写入时间）分别给；
  · credential 判据不得依赖 Chrome 在跑（读 profile 的 Cookies SQLite）；
  · rc 只在 credential 缺失时非 0；
  · `--help` 必须短路（旧版当未知参数 ⇒ 真开了一个窗口）。

这些用例都用**合成 profile**（临时目录 + sqlite），不读真 profile、不起 Chrome。
"""
import importlib.util
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COLLECTOR = PROJECT_ROOT / 'llm-radar-collector.py'


def _mod():
    spec = importlib.util.spec_from_file_location('lr_chrome_status', COLLECTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _chrome_us(dt):
    return int((dt - datetime(1601, 1, 1, tzinfo=timezone.utc)).total_seconds() * 1_000_000)


def make_profile(tmp_path, rows):
    """造一个最小 profile：Default/Cookies + 给定 cookie 行 (name, host, expires, created)。"""
    db_dir = tmp_path / 'Default'
    db_dir.mkdir(parents=True, exist_ok=True)
    db = db_dir / 'Cookies'
    con = sqlite3.connect(str(db))
    con.execute('CREATE TABLE cookies (name TEXT, host_key TEXT, '
                'expires_utc INTEGER, creation_utc INTEGER)')
    con.executemany('INSERT INTO cookies VALUES (?,?,?,?)', rows)
    con.commit()
    con.close()
    return tmp_path


FUTURE = datetime.now(timezone.utc) + timedelta(days=365)
PAST = datetime.now(timezone.utc) - timedelta(days=3)
WRITTEN = datetime(2026, 11, 12, 1, 12, 33, tzinfo=timezone.utc)


class TestCredentialWithoutChrome:
    def test_reads_auth_token_from_profile_db(self, tmp_path):
        """Chrome 未运行时也能判「已登录」，并给出 auth_token 写入时间"""
        prof = make_profile(tmp_path, [
            ('auth_token', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN)),
            ('ct0', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN)),
            ('guest_id', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN)),
        ])
        cred = _mod()._chrome_credential(prof)
        assert cred['credential'] is True
        assert cred['auth_at'] == '2026-11-12T01:12:33Z'
        assert cred['auth_expires_at'].startswith(str(FUTURE.year))
        assert cred['cookies'] == 2, 'cookies 只数 x 凭据三件套（auth_token/ct0/twid），guest_id 不算'

    def test_expired_auth_token_is_not_credential(self, tmp_path):
        prof = make_profile(tmp_path, [
            ('auth_token', '.x.com', _chrome_us(PAST), _chrome_us(PAST - timedelta(days=30))),
        ])
        cred = _mod()._chrome_credential(prof)
        assert cred['credential'] is False
        assert '过期' in cred['detail']

    def test_session_cookie_never_expires_counts_as_credential(self, tmp_path):
        """expires_utc=0 是会话 cookie（Chrome 写法），不能判成过期"""
        prof = make_profile(tmp_path, [
            ('auth_token', '.x.com', 0, _chrome_us(WRITTEN)),
        ])
        assert _mod()._chrome_credential(prof)['credential'] is True

    def test_missing_profile_reports_placeholder(self, tmp_path):
        cred = _mod()._chrome_credential(tmp_path / 'nope')
        assert cred['credential'] is False
        assert '无 Cookies 数据库' in cred['detail']

    def test_db_without_x_cookies_is_not_credential(self, tmp_path):
        prof = make_profile(tmp_path, [('guest_id', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN))])
        cred = _mod()._chrome_credential(prof)
        assert cred['credential'] is False
        assert '无 auth_token' in cred['detail']


class TestStatusSplitsJudgments:
    def test_no_chrome_but_credential_present_is_rc0(self, tmp_path, monkeypatch, capsys):
        prof = make_profile(tmp_path, [('auth_token', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN))])
        mod = _mod()
        monkeypatch.setattr(mod, '_cdp_ready', lambda *a, **k: False)
        monkeypatch.setattr(mod, '_x_probe_only', lambda timeout=2.0: {'ok': True, 'class': 'http_ok',
                                                                       'elapsed': 0.3, 'via': 'direct'})
        rc = mod._cmd_chrome(['--status', '--json', '--port', '19989', '--profile', str(prof)])
        assert rc == 0, '无 Chrome 但 cookie 在 = 正常态，早报不该响'
        data = json.loads(capsys.readouterr().out)['data']
        assert data['cdp_ready'] is False
        assert data['credential'] is True
        assert data['auth_at'] == '2026-11-12T01:12:33Z'
        assert data['port'] == 19989

    def test_missing_credential_is_rc0_logged_false(self, tmp_path, monkeypatch, capsys):
        """契约 v1.0：**未登录不再是 rc=1** —— 探测跑通就 0，三态由 `logged` 承载。"""
        prof = make_profile(tmp_path, [('guest_id', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN))])
        mod = _mod()
        monkeypatch.setattr(mod, '_cdp_ready', lambda *a, **k: False)
        monkeypatch.setattr(mod, '_x_probe_only', lambda timeout=2.0: {'ok': False, 'class': 'timeout',
                                                                       'elapsed': 2.0, 'via': None})
        rc = mod._cmd_chrome(['--status', '--json', '--port', '19988', '--profile', str(prof)])
        assert rc == 0
        data = json.loads(capsys.readouterr().out)['data']
        assert data['credential'] is False
        assert data['logged'] is False
        assert 'auth_token' in data['detail']

    def test_cdp_up_but_profile_empty_uses_cdp_cookie(self, tmp_path, monkeypatch, capsys):
        """Chrome 在跑、profile 侧还没落盘 ⇒ CDP 的 auth_token 兜底（不能因此判未登录）"""
        prof = make_profile(tmp_path, [])   # 空 cookie 库
        mod = _mod()
        monkeypatch.setattr(mod, '_cdp_ready', lambda *a, **k: True)
        monkeypatch.setattr(mod, '_cdp_page_targets', lambda *a, **k: [{'type': 'page'}])
        monkeypatch.setattr(mod, '_cdp_call',
                            lambda *a, **k: {'cookies': [{'name': 'auth_token'}, {'name': 'ct0'}]})
        monkeypatch.setattr(mod, '_x_probe_only', lambda timeout=2.0: {'ok': True, 'class': 'http_ok',
                                                                       'elapsed': 0.3, 'via': 'proxy'})
        rc = mod._cmd_chrome(['--status', '--json', '--port', '19987', '--profile', str(prof)])
        assert rc == 0
        data = json.loads(capsys.readouterr().out)['data']
        assert data['cdp_ready'] is True and data['page_targets'] == 1
        assert data['credential'] is True and data.get('source_mismatch') is True

    def test_status_never_ensures_proxy(self, tmp_path, monkeypatch):
        """--status 零副作用：绝不调用网络门（会拉起 FlClash）"""
        prof = make_profile(tmp_path, [('auth_token', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN))])
        mod = _mod()
        monkeypatch.setattr(mod, '_cdp_ready', lambda *a, **k: False)
        monkeypatch.setattr(mod, '_x_probe_only', lambda timeout=2.0: {'ok': True, 'class': 'http_ok',
                                                                       'elapsed': 0.3, 'via': 'direct'})
        monkeypatch.setattr(mod, '_x_network_gate',
                            lambda **kw: (_ for _ in ()).throw(AssertionError('--status 不得拉起代理')))
        assert mod._cmd_chrome(['--status', '--port', '19986', '--profile', str(prof)]) == 0


class TestStatusNetworkBudget:
    def test_status_probe_budget_is_at_least_3s(self, tmp_path, monkeypatch):
        """状态页的网络行不能卡在 2.0s 边界: 实测「直连 timeout 2.0s + 经代理 200 @2.19s」
        会让 --status 自相矛盾地报「不可达」（2026-11-29 真机）。预算钉死 ≥3s。"""
        prof = make_profile(tmp_path, [('auth_token', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN))])
        mod = _mod()
        seen = {}

        def fake_probe(timeout=0):
            seen['timeout'] = timeout
            return {'ok': True, 'class': 'http_ok', 'elapsed': 0.3, 'via': 'proxy'}

        monkeypatch.setattr(mod, '_cdp_ready', lambda *a, **k: False)
        monkeypatch.setattr(mod, '_x_probe_only', fake_probe)
        assert mod._cmd_chrome(['--status', '--json', '--port', '19985', '--profile', str(prof)]) == 0
        assert seen['timeout'] >= 3.0, f'--status 探测预算应 ≥3s, 实际 {seen["timeout"]}'


class TestChromeHelpShortCircuit:
    @pytest.mark.parametrize('flag', ['--help', '-h', 'HELP'])
    def test_help_prints_usage_without_launching(self, flag, monkeypatch, capsys):
        """`lr chrome --help` 旧版是未知参数 ⇒ 直接起窗；现在必须短路"""
        mod = _mod()
        monkeypatch.setattr(mod, 'subprocess',
                            type('P', (), {'Popen': staticmethod(
                                lambda *a, **k: (_ for _ in ()).throw(AssertionError('--help 不得起窗')))}))
        monkeypatch.setattr(mod, '_x_network_gate',
                            lambda **kw: (_ for _ in ()).throw(AssertionError('--help 不得碰网络门')))
        monkeypatch.setattr(mod, '_cdp_ready',
                            lambda *a, **k: (_ for _ in ()).throw(AssertionError('--help 不得探测 CDP')))
        assert mod._cmd_chrome([flag]) == 0
        out = capsys.readouterr().out
        assert '用法: lr chrome' in out
        assert '--status [--json]' in out
