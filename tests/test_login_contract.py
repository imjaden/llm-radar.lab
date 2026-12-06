#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""登录巡检契约 v1.0 对齐（hermes-manager `skills-governance/login-check-contract.md` §7）。

覆盖三条对外承诺：
  ① 三态穷举 —— `logged` 由**双源并集**派生：任一源有 token ⇒ True；读得到但都没 token ⇒ False；
                 两源都读不到 ⇒ None（探测面退化，不参与告警，别写成未登录）。
  ② rc 三档  —— 0 = 探测跑通（含未登录）；2 = 两源都用尽；**不再返回 1**。
  ③ 双源自证 —— 「库坏 + CDP 有 token」必须仍是 True/0（不许把并集实现改回单源）。

另钉四条必带字段（provider / logged / kind / checked_at / evidence）与「checked_at 是探测时刻」。
"""
import importlib.util
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COLLECTOR = PROJECT_ROOT / 'llm-radar-collector.py'
NOW = datetime(2026, 12, 6, 12, 0, tzinfo=timezone.utc)
WRITTEN = NOW - timedelta(days=1)
FUTURE = NOW + timedelta(days=300)


def _mod():
    spec = importlib.util.spec_from_file_location('lr_login_contract', COLLECTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _chrome_us(dt):
    return int((dt - datetime(1601, 1, 1, tzinfo=timezone.utc)).total_seconds() * 1_000_000)


def make_profile(tmp_path, rows):
    """最小 profile：tmp/Default/Cookies；rows = (name, host_key, expires_utc, creation_utc)。"""
    db_dir = tmp_path / 'Default'
    db_dir.mkdir(parents=True, exist_ok=True)
    db = db_dir / 'Cookies'
    con = sqlite3.connect(str(db))
    con.execute('CREATE TABLE cookies (name TEXT, host_key TEXT, expires_utc INTEGER, creation_utc INTEGER)')
    con.executemany('INSERT INTO cookies VALUES (?,?,?,?)', rows)
    con.commit()
    con.close()
    return tmp_path


def _no_net(monkeypatch, mod):
    monkeypatch.setattr(mod, '_x_probe_only',
                        lambda timeout=2.0: {'ok': True, 'class': 'http_ok', 'elapsed': 0.2, 'via': 'direct'})


def _run(mod, monkeypatch, tmp_path, capsys, *, cdp_ready, cdp_cookies=None, cdp_raises=False, rows=None,
         port='19970'):
    _no_net(monkeypatch, mod)
    monkeypatch.setattr(mod, '_cdp_ready', lambda *a, **k: cdp_ready)
    monkeypatch.setattr(mod, '_cdp_page_targets', lambda *a, **k: [{'type': 'page'}] if cdp_ready else None)

    def fake_call(*a, **k):
        if cdp_raises:
            raise RuntimeError('CDP 读失败')
        return {'cookies': [{'name': n} for n in (cdp_cookies or [])]}

    monkeypatch.setattr(mod, '_cdp_call', fake_call)
    prof = Path(tmp_path) / 'no-such-profile' if rows is None else make_profile(
        Path(tmp_path) / 'prof', rows)
    rc = mod._cmd_chrome(['--status', '--json', '--port', port, '--profile', str(prof)])
    return rc, json.loads(capsys.readouterr().out)['data']


X_TOKEN = [('auth_token', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN))]
X_NO_TOKEN = [('guest_id', '.x.com', _chrome_us(FUTURE), _chrome_us(WRITTEN))]


class TestTriState:
    def test_profile_has_token_cdp_down(self, tmp_path, monkeypatch, capsys):
        rc, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=False, rows=X_TOKEN)
        assert (data['logged'], rc) == (True, 0)

    def test_profile_readable_without_token_cdp_down_is_false_not_null(self, tmp_path, monkeypatch, capsys):
        """最常见的一格：Chrome 没起、库读得到但没有 auth_token ⇒ 掉登录，必须 False（不是 null）。"""
        rc, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=False, rows=X_NO_TOKEN)
        assert (data['logged'], rc) == (False, 0)

    def test_both_sources_unreadable_is_null_and_rc2(self, tmp_path, monkeypatch, capsys):
        rc, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=False, rows=None)
        assert (data['logged'], rc) == (None, 2)

    def test_cdp_readable_without_token_profile_broken_is_false(self, tmp_path, monkeypatch, capsys):
        """混态：库坏 + CDP 可读无 token ⇒ 也是掉登录（False），不是 null。"""
        rc, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=True, cdp_cookies=['guest_id'],
                        rows=None)
        assert (data['logged'], rc) == (False, 0)

    def test_cdp_read_error_counts_as_unreadable(self, tmp_path, monkeypatch, capsys):
        """CDP 就绪但读异常 ⇒ 不算「读得到」；库也坏 ⇒ null + 2。"""
        rc, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=True, cdp_raises=True, rows=None)
        assert (data['logged'], rc) == (None, 2)


class TestUnionNotBroken:
    def test_profile_broken_but_cdp_has_token_is_true_and_rc0(self, tmp_path, monkeypatch, capsys):
        """双源并集回归钉子：这条从 0 掉到 2 就是能力回退。"""
        rc, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=True, cdp_cookies=['auth_token'],
                        rows=None)
        assert (data['logged'], rc) == (True, 0)
        assert data['credential'] is True and data.get('source_mismatch') is True


class TestContractFields:
    def test_five_fields_present_and_types(self, tmp_path, monkeypatch, capsys):
        _, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=False, rows=X_TOKEN)
        for key in ('provider', 'logged', 'kind', 'checked_at', 'evidence'):
            assert key in data, key
        assert data['provider'] == 'x' and data['kind'] == 'cookie'
        assert isinstance(data['logged'], bool)
        assert data['evidence']
        # 守卫：evidence 只写通道/名字，出现 `=` 或长十六进制串就是泄漏 cookie 值
        assert '=' not in data['evidence']
        assert not any(len(tok) > 16 and all(c in '0123456789abcdef' for c in tok.lower())
                       for tok in data['evidence'].split())

    def test_checked_at_is_probe_time_not_auth_at(self, tmp_path, monkeypatch, capsys):
        _, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=False, rows=X_TOKEN)
        assert data['checked_at'] != data['auth_at']
        # 带时区偏移的 ISO8601（不是 UTC 的 Z 形态）
        assert data['checked_at'][-6] in '+-' and data['checked_at'][-3] == ':'

    def test_legacy_fields_kept(self, tmp_path, monkeypatch, capsys):
        _, data = _run(_mod(), monkeypatch, tmp_path, capsys, cdp_ready=False, rows=X_TOKEN)
        for key in ('cdp_ready', 'credential', 'auth_at', 'auth_expires_at', 'cookies', 'detail'):
            assert key in data, key
