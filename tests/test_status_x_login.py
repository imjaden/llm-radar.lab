#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P2（daily-checker 转交 2026-11-29）—— `lr status --json` 的「X 登录」判据。

契约：
  · 追加在 checks **末尾**（既有 6 项索引不动）；value 形如 `已登录 · 凭证 2.1h 前` / `未登录` /
    `未知（读不到 profile）`；status = ok / warning / info；
  · 判据**只读 profile 凭证**（auth_token 存在性 + 写入时间），不探 CDP、不看 Chrome 是否启动。

反例判据（判别力）：同一份数据下把 `_chrome_credential` 换成「无 auth_token」⇒ 必须变 warning，
而不是继续 ok —— 证明这一行真的由凭证决定，不是顺带绿。
"""
import importlib.util
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COLLECTOR = PROJECT_ROOT / 'llm-radar-collector.py'
NOW = datetime(2026, 11, 29, 16, 30, tzinfo=timezone.utc)


def _mod():
    spec = importlib.util.spec_from_file_location('lr_x_login', COLLECTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _cred(ok, auth_at=None, detail='auth_token 在（.x.com）'):
    return {'credential': ok, 'auth_at': auth_at, 'auth_expires_at': None,
            'cookies': 3 if ok else 0, 'detail': detail, 'source': 'profile'}


def _check(result, label):
    """按 label 取 checks 行 —— 不用 checks[-1]，免得每次追加新行都要改定位。"""
    for ch in result['checks']:
        if ch['label'] == label:
            return ch
    raise AssertionError(f'checks 缺 {label}: {[c["label"] for c in result["checks"]]}')


class TestXLoginValue:
    def test_logged_in_reports_credential_age(self, monkeypatch):
        mod = _mod()
        written = (NOW - timedelta(hours=2.1)).strftime('%Y-%m-%dT%H:%M:%SZ')
        monkeypatch.setattr(mod, '_chrome_credential', lambda profile: _cred(True, written))
        value, status = mod._x_login_check(now=NOW)
        assert (value, status) == ('已登录 · 凭证 2.1h 前', 'ok')

    def test_recent_login_uses_minutes(self, monkeypatch):
        mod = _mod()
        written = (NOW - timedelta(minutes=7)).strftime('%Y-%m-%dT%H:%M:%SZ')
        monkeypatch.setattr(mod, '_chrome_credential', lambda profile: _cred(True, written))
        assert mod._x_login_check(now=NOW) == ('已登录 · 凭证 7m 前', 'ok')

    def test_old_login_uses_days(self, monkeypatch):
        mod = _mod()
        written = (NOW - timedelta(days=5)).strftime('%Y-%m-%dT%H:%M:%SZ')
        monkeypatch.setattr(mod, '_chrome_credential', lambda profile: _cred(True, written))
        assert mod._x_login_check(now=NOW) == ('已登录 · 凭证 5.0d 前', 'ok')

    def test_future_timestamp_clamped(self, monkeypatch):
        """时钟偏移不得打出「-0.3h 前」"""
        mod = _mod()
        written = (NOW + timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')
        monkeypatch.setattr(mod, '_chrome_credential', lambda profile: _cred(True, written))
        assert '-' not in mod._x_login_check(now=NOW)[0]

    def test_not_logged_in_is_warning(self, monkeypatch):
        mod = _mod()
        monkeypatch.setattr(mod, '_chrome_credential',
                            lambda profile: _cred(False, None, 'profile 内无 auth_token（需人工登录；cookie 库共 8 条）'))
        assert mod._x_login_check(now=NOW) == ('未登录', 'warning')

    @pytest.mark.parametrize('detail', ['profile 内无 Cookies 数据库 (/x/y)',
                                        '读 cookie 失败: OpError: unable to open database file'])
    def test_unreadable_profile_is_info_not_warning(self, detail, monkeypatch):
        """读不到 profile 时不许制造告警（夜间无 Chrome / 无 profile 是常态）"""
        mod = _mod()
        monkeypatch.setattr(mod, '_chrome_credential', lambda profile: _cred(False, None, detail))
        assert mod._x_login_check(now=NOW) == ('未知（读不到 profile）', 'info')

    def test_credential_exception_is_info(self, monkeypatch):
        mod = _mod()
        monkeypatch.setattr(mod, '_chrome_credential',
                            lambda profile: (_ for _ in ()).throw(OSError('boom')))
        assert mod._x_login_check(now=NOW) == ('未知（读不到 profile）', 'info')

    def test_no_auth_at_still_ok(self, monkeypatch):
        mod = _mod()
        monkeypatch.setattr(mod, '_chrome_credential', lambda profile: _cred(True, None))
        assert mod._x_login_check(now=NOW) == ('已登录 · 凭证时间未知', 'ok')


class TestStatusWiring:
    def test_check_is_appended_after_existing_rows(self, monkeypatch):
        """既有 6 项顺序不动；「X 登录」紧随其后（后续追加的新行只许排在它后面）"""
        mod = _mod()
        monkeypatch.setattr(mod, '_chrome_credential',
                            lambda profile: _cred(True, (NOW - timedelta(hours=1)).strftime('%Y-%m-%dT%H:%M:%SZ')))
        collector = mod._silent_collector()
        result = collector.status(json_mode=False, now=NOW.replace(tzinfo=None))
        labels = [c['label'] for c in result['checks']]
        assert labels[:6] == ['数据日期', '实体数', '质量门禁', 'Git 同步', '热点数', '外部依赖']
        assert labels.index('X 登录') == 6
        assert _check(result, 'X 登录')['status'] in ('ok', 'warning', 'info')

    def test_warning_does_not_flip_main_status(self, monkeypatch):
        """X 未登录只作 checks 附属 warning，不改主 status（主 status 仍由数据/凭据看 DeepSeek 决定）"""
        mod = _mod()
        monkeypatch.setattr(mod, '_chrome_credential',
                            lambda profile: _cred(False, None, 'profile 内无 auth_token（需人工登录）'))
        collector = mod._silent_collector()
        before = collector.status(json_mode=False, now=NOW.replace(tzinfo=None))
        assert _check(before, 'X 登录')['value'] == '未登录'
        assert 'X' not in before['message'], '主 status message 不该被 X 登录吸收'
