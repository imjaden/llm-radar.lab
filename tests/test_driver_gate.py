"""CL021 chromedriver 版本漂移闸门（fail-fast + typed reason + rc）。

钉子（方案 §5 / §9 + 评审 DR-1…DR-4）:
  · T1 漂移判定: Chrome 主版本 ≠ 驱动主版本 ⇒ blocked, 两侧版本号齐全
  · T2 fetch_all 短路且**不重置** P1 预置的 skip 标记（DR-2: 判定必须在 `fetch_skipped = {}` 之后）
  · T3 run() 短路: 不进 _sync_remote / 不抓源 / 仍走推送通道（DR-1）/ error_kind 不被覆盖（DR-4）
  · T4 匹配放行: 6 源照常抓取（AC-2 回归钉子）
  · T5 显式 $CHROMEDRIVER 仍排第一、仍阻断; 逃生阀放行
  · T6/T7 Chrome 缺失 / 驱动缺失 ⇒ 不阻断（保持 2026-10-09 起的语义）
  · T8 指标形状: last_error.kind / run_history[].error_kind / source_health 跳过语义
  · T9 判定用的 Chrome 与启动用的 binary 同源（§7.6）
  · T10 rc 映射: ok/skip→0, fail→1, driver_blocked→2

全部用例只跑 fake `--version` 脚本，不起浏览器。
"""
import json
from pathlib import Path

import pytest

from conftest import import_collector


# ===== 夹具 =====

def make_fake_binary(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f'#!/usr/bin/env bash\necho "{text}"\n', encoding='utf-8')
    path.chmod(0o755)
    return path


def fake_driver(home, version='156.0.8078.47'):
    """把 fake 驱动落进 ~/.wdm 的当前布局（.../chromedriver-<arch>/chromedriver）。"""
    return make_fake_binary(
        Path(home) / '.wdm' / 'drivers' / 'chromedriver' / 'mac-arm64' / version
        / 'chromedriver-mac-arm64' / 'chromedriver',
        f'ChromeDriver {version} (refs/branch-heads/x)')


@pytest.fixture
def mod():
    return import_collector()


class Sink:
    """收集日志输出（闸门只许打一条主告警, 用计数钉住）。"""

    def __init__(self):
        self.ok, self.err, self.info, self.warn = [], [], [], []

    def attach(self, c):
        c._print_ok = self.ok.append
        c._print_err = self.err.append
        c._print_info = self.info.append
        c._print_warn = self.warn.append
        return self


def build(mod, tmp_path, monkeypatch, chrome_major: int | None = 158,
          chrome_full: str | None = '158.0.8127.36'):
    """干净 collector: HOME 在 tmp（隔离 STABLE 指针）, 只跑 fake --version, 不碰 git/网络。"""
    home = tmp_path / 'home'
    home.mkdir(exist_ok=True)
    monkeypatch.setenv('HOME', str(home))
    for k in ('CHROMEDRIVER', 'CHROMEDRIVER_PATH', 'LLM_RADAR_ALLOW_DRIVER_MISMATCH'):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(mod.shutil, 'which', lambda name: None)
    monkeypatch.setattr(mod.LLMRadarCollector, '_chrome_major_version',
                        classmethod(lambda cls: chrome_major))
    monkeypatch.setattr(mod.LLMRadarCollector, '_chrome_full_version',
                        classmethod(lambda cls: chrome_full))
    c = mod.LLMRadarCollector()
    c.api_key = 'test-key'
    c._skip_push = True
    c.data_dir = tmp_path / 'data'
    c.data_dir.mkdir(exist_ok=True)
    c.fetch_cache_path = c.data_dir / 'fetch_cache.json'
    Sink().attach(c)
    return c, home


# ===== T1 漂移判定 =====

def test_gate_blocks_on_major_mismatch(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)
    driver = fake_driver(home, '156.0.8078.47')

    gate = c._driver_gate()

    assert gate['blocked'] is True
    assert gate['ok'] is False
    assert gate['reason'] == 'driver_version_mismatch'
    assert gate['driver_major'] == 156 and gate['chrome_major'] == 158
    assert gate['path'] == str(driver), '必须指向实际会被 Selenium 使用的那个驱动'
    assert gate['source'] == 'wdm'
    assert '158.0.8127.36' in gate['detail'] and '156.0.8078.47' in gate['detail'], \
        '告警必须同时给出 Chrome 与驱动两侧版本'


def test_gate_result_is_cached_between_p1_and_p2(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)
    fake_driver(home, '156.0.8078.47')
    probes = []
    monkeypatch.setattr(mod.LLMRadarCollector, '_probe_chromedriver',
                        classmethod(lambda cls, warn_on_mismatch=True: probes.append(1) or ('/x', 'wdm', 156)))
    c._driver_gate()
    c._driver_gate()
    assert len(probes) == 1, '同轮 P1/P2 只探测一次（0.66s 成本不得翻倍）'


# ===== T2 P2 短路（DR-2: 判定在 fetch_skipped 重置之后） =====

def test_fetch_all_short_circuits_without_touching_sources(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)
    fake_driver(home, '156.0.8078.47')
    calls = []
    monkeypatch.setattr(c, 'fetch_source', lambda k: calls.append(k) or {'source': k})
    monkeypatch.setattr(mod.time, 'sleep', lambda *a, **k: None)

    assert c.fetch_all(['qbitai', 'infoq']) == []
    assert calls == [], '漂移轮不得消耗任何浏览器初始化'
    assert c.fetch_skipped == {'qbitai': 'driver_version_mismatch',
                               'infoq': 'driver_version_mismatch'}


def test_gate_runs_after_fetch_skipped_reset(mod, tmp_path, monkeypatch):
    """DR-2 组合行为: 预置（P1 口径）被重置, 但闸门判定在其后 ⇒ 漂移标记仍在。

    若把 gate 挪到 `self.fetch_skipped = {}` 之前, 本用例会读到空 dict ⇒ 红。
    """
    c, home = build(mod, tmp_path, monkeypatch)
    fake_driver(home, '156.0.8078.47')
    sink = Sink().attach(c)
    c.fetch_skipped = {'infoq': 'degraded'}          # P1 预置（上一轮/全量口径）
    monkeypatch.setattr(c, 'fetch_source', lambda k: {'source': k})

    assert c.fetch_all(['qbitai']) == []

    assert c.fetch_skipped == {'qbitai': 'driver_version_mismatch'}, \
        '重置必须发生（infoq 陈旧标记消失）, 且闸门标记必须在重置之后写入'
    assert len([m for m in sink.err if 'chromedriver 版本漂移' in m]) == 1


# ===== T3 run() 短路: 不进 git 同步 / 不抓源 / 推送通道（DR-1） / 连续块（DR-4） =====

def test_run_short_circuits_before_sync_and_keeps_push_channel(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)
    fake_driver(home, '156.0.8078.47')
    sync_calls, pushes, observed = [], [], []
    c._sync_remote = lambda: sync_calls.append(1)
    c._push_ahead_on_skip = lambda: pushes.append(1)
    c._observe = lambda res, **kw: observed.append((res, kw))

    assert c.run(force=True) is False

    assert sync_calls == [], '短路必须早于 _sync_remote（git fetch timeout=90 会破 5s 预算）'
    assert pushes == [1], 'DR-1: 漂移轮也要走「已提交未推送」的独立推送通道'
    assert observed and observed[0][0] is False
    assert c._last_error['kind'] == 'driver_version_mismatch', 'DR-4: 连续块内不得再 _note_error'
    assert c._run_outcome == 'driver_blocked'
    results = observed[0][1]['fetch_results']
    assert set(results) == set(mod.SOURCES) | {'_source_keys'}
    assert all(results[k] == {'success': None, 'skipped': 'driver_version_mismatch'}
               for k in mod.SOURCES)


def test_run_single_source_marks_only_target_keys(mod, tmp_path, monkeypatch):
    """DR-3: skip 标记键集 = 本轮 target_keys（单源调用不得写全 6 源）。"""
    c, home = build(mod, tmp_path, monkeypatch)
    fake_driver(home, '156.0.8078.47')
    observed = []
    c._push_ahead_on_skip = lambda: None
    c._observe = lambda res, **kw: observed.append((res, kw))

    assert c.run(['qbitai'], force=True) is False

    results = observed[0][1]['fetch_results']
    assert set(results) == {'qbitai', '_source_keys'}
    assert results['qbitai'] == {'success': None, 'skipped': 'driver_version_mismatch'}


def test_drift_round_prints_one_warning_only(mod, tmp_path, monkeypatch):
    """AC-1 口径: 主串「chromedriver 版本漂移」只出现 1 次, 且不出现 Selenium 失败噪音。"""
    c, home = build(mod, tmp_path, monkeypatch)
    fake_driver(home, '156.0.8078.47')
    sink = Sink().attach(c)
    c._push_ahead_on_skip = lambda: None
    c._observe = lambda res, **kw: None

    c.run(force=True)

    hits = [m for m in sink.err if 'chromedriver 版本漂移' in m]
    assert len(hits) == 1
    assert not any('Selenium 初始化失败' in m or '重启驱动' in m for m in sink.err + sink.info)


# ===== T4 匹配放行（AC-2 回归钉子） =====

def test_gate_allows_matching_driver_and_fetch_all_runs_all_sources(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)
    driver = fake_driver(home, '158.0.8127.36')

    gate = c._driver_gate()
    assert gate['ok'] is True and gate['blocked'] is False and gate['reason'] is None
    assert gate['path'] == str(driver)

    calls = []
    monkeypatch.setattr(c, 'fetch_source', lambda k: calls.append(k) or {'source': k})
    monkeypatch.setattr(mod.time, 'sleep', lambda *a, **k: None)
    monkeypatch.setattr(mod, '_is_flclash_running', lambda: True)
    monkeypatch.setattr(mod, '_ensure_flclash_ready', lambda timeout=None: True)

    results = c.fetch_all()
    assert calls == list(mod.SOURCES), '匹配场景必须 6 源全跑（AC-2 不回归）'
    assert len(results) == len(mod.SOURCES)
    assert c.fetch_skipped == {}


# ===== T5 显式 $CHROMEDRIVER + 逃生阀 =====

def test_explicit_env_driver_is_probed_first_and_still_blocks(mod, tmp_path, monkeypatch, capsys):
    c, home = build(mod, tmp_path, monkeypatch)
    explicit = make_fake_binary(tmp_path / 'explicit' / 'chromedriver',
                                'ChromeDriver 154.0.8037.92 (ref)')
    fake_driver(home, '156.0.8078.47')          # 无版本匹配项 ⇒ 排除「匹配优先于显式」的干扰
    monkeypatch.setenv('CHROMEDRIVER', str(explicit))

    gate = c._driver_gate()
    assert gate['path'] == str(explicit), '$CHROMEDRIVER 仍是候选序第 1（优先级不变）'
    assert gate['source'] == 'env'
    assert gate['blocked'] is True, '显式指定不表达「忽略版本」⇒ 仍阻断'
    assert '显式' in gate['detail']

    # 逃生阀: 显式诊断场景不被锁死, 但仍留一条 warn
    monkeypatch.setenv('LLM_RADAR_ALLOW_DRIVER_MISMATCH', '1')
    sink = Sink().attach(c)
    relaxed = c._driver_gate(refresh=True)
    assert relaxed['blocked'] is False
    assert relaxed['reason'] == 'driver_version_mismatch_allowed'
    assert len(sink.warn) == 1 and '版本漂移' in sink.warn[0]
    assert '158.0.8127.36' in sink.warn[0] and '154.0.8037.92' in sink.warn[0]


# ===== T6 / T7 不阻断的两条宽松路径 =====

def test_gate_tolerates_missing_chrome(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch, chrome_major=None, chrome_full=None)
    fake_driver(home, '156.0.8078.47')
    sink = Sink().attach(c)

    gate = c._driver_gate()

    assert gate['ok'] is True and gate['blocked'] is False
    assert gate['reason'] == 'chrome_missing'
    assert sink.err + sink.warn == [], 'Chrome 缺失不是漂移, 不得报警'


def test_gate_tolerates_missing_driver(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)

    gate = c._driver_gate()

    assert gate['ok'] is True and gate['blocked'] is False
    assert gate['reason'] == 'driver_missing', '保持既有语义: 交给 _init_driver 自己报错'


def test_resolve_chromedriver_prefers_stable_pointer(mod, tmp_path, monkeypatch):
    """§6.3 B2: 守卫写好的稳定指针排在 ~/.wdm 之前（守卫已装好但 lr 没注入 env 时自愈）。"""
    c, home = build(mod, tmp_path, monkeypatch)
    stable = make_fake_binary(home / 'Library' / 'Application Support' / 'llm-radar'
                              / 'chromedriver' / 'chromedriver',
                              'ChromeDriver 158.0.8127.36 (ref)')
    fake_driver(home, '156.0.8078.47')

    gate = c._driver_gate()

    assert gate['path'] == str(stable) and gate['source'] == 'stable'
    assert gate['blocked'] is False


# ===== T8 指标形状（DR-3 + DR-4） =====

def test_drift_round_metrics_shape(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)
    fake_driver(home, '156.0.8078.47')
    c._push_ahead_on_skip = lambda: None
    c.project_root = tmp_path            # git 不在 repo 里跑
    c._dispatch_alerts = lambda metrics: None

    assert c.run(['qbitai'], force=True) is False

    metrics = json.loads((c.data_dir / 'metrics.json').read_text(encoding='utf-8'))
    assert metrics['last_error']['kind'] == 'driver_version_mismatch'
    last = metrics['run_history'][-1]
    assert last['success'] is False
    assert last['error_kind'] == 'driver_version_mismatch', 'DR-4: 最终 error_kind 不得被覆盖'
    sh = metrics['source_health']['qbitai']
    assert sh['last_skipped'] == 'driver_version_mismatch'
    assert sh['consecutive_fails'] == 0, '跳过不是失败 ⇒ 不得推进降级计数'
    assert 'last_time' not in sh, 'last_time 只由真实尝试更新（否则冷却窗口被跳过顶开）'
    assert 'infoq' not in metrics['source_health'], 'DR-3: 单源轮不得写其它源'


def test_success_round_history_has_null_error_kind(mod, tmp_path, monkeypatch):
    c, home = build(mod, tmp_path, monkeypatch)
    c._dispatch_alerts = lambda metrics: None
    c._observe(True, fetch_results={'qbitai': {'success': True}})
    last = json.loads((c.data_dir / 'metrics.json').read_text(encoding='utf-8'))['run_history'][-1]
    assert last['success'] is True and last['error_kind'] is None


# ===== T9 Chrome 判定与启动同源 =====

def test_chrome_version_and_launch_binary_share_candidate_order(mod, tmp_path, monkeypatch):
    first = make_fake_binary(tmp_path / 'chrome-158', 'Google Chrome 158.0.8127.36')
    second = make_fake_binary(tmp_path / 'chrome-150', 'Google Chrome 150.0.1.2')
    monkeypatch.setattr(mod.LLMRadarCollector, '_chrome_candidates',
                        classmethod(lambda cls: [str(first), str(second)]))

    assert mod.LLMRadarCollector._resolve_chrome_binary() == str(first)
    assert mod.LLMRadarCollector._chrome_major_version() == 158, \
        '比对的 Chrome 与 opts.binary_location 必须是同一条路径'


# ===== T10 rc 映射（方案 §7.5） =====

@pytest.mark.parametrize('outcome,ok,expected', [
    ('ok', True, 0),
    ('skip', False, 0),          # 6h 防抖跳过不是故障
    ('fail', False, 1),
    ('driver_blocked', False, 2),
])
def test_cli_run_rc_mapping(mod, monkeypatch, outcome, ok, expected):
    class _Stub:
        _driver_gate_result = None

        def __init__(self):
            self._run_outcome = outcome

        def run(self, source_keys=None, force=False):
            self._run_outcome = outcome
            return ok

    monkeypatch.setattr(mod, 'LLMRadarCollector', _Stub)
    monkeypatch.setattr(mod, '_load_dotenv', lambda: True)
    monkeypatch.setattr(mod.sys, 'argv', ['llm-radar-collector.py', 'run', '--force'])

    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert exc.value.code == expected
