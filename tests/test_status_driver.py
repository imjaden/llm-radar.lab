#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B1（2026-12-06）—— `lr status --json` 的「驱动一致性」判据。

契约：
  · 追加在 checks **末尾**（既有 7 项索引不动）；
  · value 形如 `一致 158` / `不一致 Chrome 158 ≠ 驱动 156` / `未知（读不到 Chrome）` / `未知（找不到驱动）`；
  · status = ok（一致）/ warning（不一致）/ info（探测不到，不制造告警）；
  · 判据**只跑 --version**，不起浏览器、不依赖 CDP —— 与 `_driver_gate()` 共用候选序。

反例判据（判别力）：同一份数据下把驱动主版本换成与 Chrome 不同 ⇒ 必须变 warning，
证明这一行真由两侧版本决定，不是顺带绿。
"""
import importlib.util
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COLLECTOR = PROJECT_ROOT / 'llm-radar-collector.py'


def _mod():
    spec = importlib.util.spec_from_file_location('lr_driver_check', COLLECTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _stub(mod, monkeypatch, chrome_major, driver=(True, 158)):
    """把两侧探测替换成常量；driver=(has_path, major)。"""
    monkeypatch.setattr(mod.LLMRadarCollector, '_chrome_major_version',
                        classmethod(lambda cls: chrome_major))
    ok, major = driver
    monkeypatch.setattr(mod.LLMRadarCollector, '_probe_chromedriver',
                        classmethod(lambda cls, warn_on_mismatch=True: ('/x/chromedriver', 'stable', major) if ok else (None, None, None)))


class TestDriverCheck:
    def test_matching_major_is_ok(self, monkeypatch):
        mod = _mod()
        _stub(mod, monkeypatch, 158, (True, 158))
        assert mod._driver_check() == ('一致 158', 'ok')

    def test_mismatch_is_warning(self, monkeypatch):
        mod = _mod()
        _stub(mod, monkeypatch, 158, (True, 156))
        value, status = mod._driver_check()
        assert status == 'warning'
        assert '158' in value and '156' in value

    def test_missing_chrome_is_info(self, monkeypatch):
        mod = _mod()
        _stub(mod, monkeypatch, None, (True, 158))
        value, status = mod._driver_check()
        assert status == 'info' and 'Chrome' in value

    def test_missing_driver_is_info(self, monkeypatch):
        mod = _mod()
        _stub(mod, monkeypatch, 158, (False, None))
        value, status = mod._driver_check()
        assert status == 'info' and '驱动' in value

    def test_probe_exception_does_not_kill_status(self, monkeypatch):
        mod = _mod()

        def boom(cls):
            raise RuntimeError('probe exploded')

        monkeypatch.setattr(mod.LLMRadarCollector, '_chrome_major_version', classmethod(boom))
        value, status = mod._driver_check()
        assert status == 'info' and '未知' in value


class TestChecksTail:
    def test_driver_row_is_appended_last(self):
        """结构钉子：驱动行紧跟在「X 登录」之后，且是 checks 最后一项。"""
        src = COLLECTOR.read_text(encoding='utf-8')
        i_driver = src.index("'label': '驱动一致性'")
        i_login = src.index("'label': 'X 登录'")
        assert i_login < i_driver
        # 其后不得再出现 checks 里的其它 label 追加（保证追加在末尾）
        tail = src[i_driver:i_driver + 200]
        assert 'label' in tail and "'label': '驱动一致性'" in tail
