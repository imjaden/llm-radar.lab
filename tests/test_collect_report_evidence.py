#!/usr/bin/env python3
"""告警「根因」与睡眠抑制门的判据（2026-12-12 用户裁定 §D3 + 三条诉求）。

钉住三件容易回潮的事：
  ① 无证据时**不得**再写「采集器末轮失败」（12-10 那条假根因的成因就是把「没跑」写成「失败」）
  ② 「未运行」必须来自 run_history 的末条 success=True + 间隔 > 7h（不是猜）
  ③ 睡中/合盖∧锁屏 ⇒ 空 stdout、不改 STATE、不计数，只落一行 deferred
"""
import importlib.util
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'scripts' / 'llm-radar-collect-report.py'
GATE = ROOT / 'scripts' / 'sleep_gate.py'


@pytest.fixture(scope='module')
def rf():
    spec = importlib.util.spec_from_file_location('llm_radar_collect_report_ev', REPORT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope='module')
def sg():
    spec = importlib.util.spec_from_file_location('sleep_gate_ev', GATE)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


NOW = datetime(2026, 12, 10, 8, 55)


@pytest.fixture(autouse=True)
def _no_sleep_deduction(request, monkeypatch):
    """默认不扣睡眠时长（真 pmset 读数随机器而异，会让用例不稳定）；
    需要「扣掉睡眠」的用例自己覆盖 sleep_hours_since。"""
    if 'rf' in request.fixturenames:
        rf = request.getfixturevalue('rf')
        monkeypatch.setattr(rf, 'sleep_hours_since', lambda h, now=None: 0.0)


def _facts(age=11.2, gen='2026-12-09T21:43:06', last='2026-12-09T21:43:06',
           ok=True, kind='', fails=0, degraded=None, driver=None):
    f = {'age': age, 'gen': gen}
    h = {'last_run_at': last, 'last_run_success': ok, 'last_error_kind': kind,
         'consecutive_fails': fails, 'degraded': degraded or [],
         'driver_mismatch': driver, 'driver_sig': 'ok', 'first_fail': '',
         'sources_ok': 5, 'sources_total': 6}
    return f, h


def test_not_running_is_not_failure(rf, monkeypatch):
    """12-10 真实形态：末轮成功、之后 11.2h 没跑 ⇒ 必须说「未运行」，不许说「末轮失败」。"""
    monkeypatch.setattr(rf, 'log_failure_evidence', lambda now=None: None)
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    monkeypatch.setattr(rf, 'github_state', lambda now=None, refresh=False: {'ok': True, 'http': 200, 'ms': 400, 'error': ''})
    f, h = _facts()
    msg = rf.build_alert(f, h, ['stale'], now=NOW)
    assert '采集器未运行' in msg and '11.2h' in msg
    assert '末轮失败' not in msg, '无失败证据时不得编造失败'


def test_real_failure_names_kind_and_log_state(rf, monkeypatch):
    monkeypatch.setattr(rf, 'log_failure_evidence', lambda now=None: None)
    monkeypatch.setattr(rf, 'proxy_state', lambda: '运行中・7890 可用')
    monkeypatch.setattr(rf, 'github_state', lambda now=None, refresh=False: {'ok': True, 'http': 200, 'ms': 380, 'error': ''})
    f, h = _facts(last='2026-12-10T08:40:00', ok=False, kind='network')
    msg = rf.build_alert(f, h, ['stale'], now=NOW)
    assert '末轮失败' in msg and 'error_kind=network' in msg
    assert '日志 24h 内无失败行' in msg, '日志没证据就要说明依据是 run_history'


def test_failure_quotes_log_line_when_present(rf, monkeypatch):
    monkeypatch.setattr(rf, 'log_failure_evidence', lambda now=None: '2026-12-10 08:41:02 ❌ 抓取失败 techcrunch')
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    monkeypatch.setattr(rf, 'github_state', lambda now=None, refresh=False: {'ok': False, 'http': None, 'ms': 3001, 'error': 'timeout'})
    f, h = _facts(ok=False, kind='network', last='2026-12-10T08:40:00')
    msg = rf.build_alert(f, h, ['stale'], now=NOW)
    assert '日志末行：2026-12-10 08:41:02 ❌ 抓取失败' in msg


def test_trigger_line_states_business_reason(rf, monkeypatch):
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    f, h = _facts(fails=4, degraded=['x', 'y'])
    h['first_fail'] = '2026-12-10T06:10'
    line = rf.trigger_line(f, h, ['stale', 'fails', 'degraded'], now=NOW)
    assert line.startswith('- 触发原因：')
    for token in ('资讯数据过期', '连续失败 4 次', '信息源无法访问：x、y', '未运行'):
        assert token in line


def test_deps_line_reports_proxy_and_github(rf, monkeypatch):
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    monkeypatch.setattr(rf, 'github_state', lambda now=None, refresh=False: {'ok': False, 'http': None, 'ms': 3000, 'error': 'timeout'})
    line = rf.deps_line(NOW)
    assert 'FlClash 未运行' in line and 'GitHub 不可达' in line


def test_github_probe_failure_is_not_blocking(rf, monkeypatch):
    """探测异常只能降级成 unknown，不能让告警本身炸掉。"""
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    monkeypatch.setattr(rf, 'github_state', lambda now=None, refresh=False: {'ok': None, 'http': None, 'ms': None, 'error': 'unavailable'})
    assert 'GitHub 未知' in rf.deps_line(NOW)


def test_sleep_gate_compound_rule(sg):
    """合盖 ∧ 锁屏 才算；只合盖不锁屏不抑制（用户口径里的 ∧）。"""
    now = datetime.now().astimezone()

    def fake(pm_event, lid, lock, minutes_ago=30):
        def run(cmd):
            joined = ' '.join(cmd)
            if cmd[0] == 'pmset':
                ts = (now - timedelta(minutes=minutes_ago)).strftime('%Y-%m-%d %H:%M:%S')
                return f'{ts} +0800 {pm_event}                something\n'
            if 'AppleClamshellState' in joined:
                return f'   "AppleClamshellState" = {lid}\n'
            return f'  "IOConsoleLocked" => {lock}\n'
        return run

    # 睡中：末事件 Sleep 且在 5 分钟宽限内
    assert sg.state(run=fake('Sleep', 'No', 'false', 1), now=now)['suppressed'] is True
    # 睡眠已过宽限（30 分钟前的 Sleep）不算睡中
    assert sg.state(run=fake('Sleep', 'No', 'false', 30), now=now)['suppressed'] is False
    assert sg.state(run=fake('Wake', 'Yes', 'true'), now=now)['suppressed'] is True
    assert sg.state(run=fake('Wake', 'Yes', 'false'), now=now)['suppressed'] is False
    assert sg.state(run=fake('Wake', 'No', 'true'), now=now)['suppressed'] is False


def test_main_suppresses_alerts_while_asleep(rf, monkeypatch, tmp_path, capsys):
    """睡中：零输出 + deferred 一行 + STATE 不落盘（醒来后能照常补发）。"""
    monkeypatch.setattr(rf, 'snapshot_facts', lambda: _facts()[0])
    monkeypatch.setattr(rf, 'health_facts', lambda: _facts()[1])
    monkeypatch.setattr(rf, 'alert_reasons', lambda f, h: ['stale'])
    monkeypatch.setattr(rf, 'sleep_gate_state', lambda now=None: {
        'suppressed': True, 'reason': '睡眠（pmset 末事件 Sleep 08:50）',
        'detail': 'pmset=Sleep 08:50:00・合盖=是・锁屏=是', 'asleep': True,
        'lid_closed': True, 'locked': True})
    state, deferred = tmp_path / 'state.json', tmp_path / 'deferred.jsonl'
    monkeypatch.setattr(rf, 'STATE', state)
    monkeypatch.setattr(rf, 'DEFERRED', deferred)
    monkeypatch.setattr(sys, 'argv', ['x', '--alert'])

    assert rf.main() == 0
    assert capsys.readouterr().out == '', '睡眠期必须空 stdout'
    assert not state.exists(), '睡眠期不得写 STATE（否则醒来被指纹吞掉）'
    rows = [json.loads(l) for l in deferred.read_text(encoding='utf-8').splitlines() if l.strip()]
    assert len(rows) == 1 and rows[0]['reasons'] == ['stale'] and rows[0]['age_h'] == 11.2


def test_main_still_alerts_when_awake(rf, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(rf, 'snapshot_facts', lambda: _facts()[0])
    monkeypatch.setattr(rf, 'health_facts', lambda: _facts()[1])
    monkeypatch.setattr(rf, 'alert_reasons', lambda f, h: ['stale'])
    monkeypatch.setattr(rf, 'sleep_gate_state', lambda now=None: {
        'suppressed': False, 'reason': '', 'detail': '', 'asleep': False,
        'lid_closed': False, 'locked': False})
    # CL041: 同时隔离 wake_grace_state —— 否则机器刚唤醒 2h 内 sleep_break_state 判 True,
    # 告警被「长睡刚醒」抑制 ⇒ 用例随真实 pmset 唤醒时间红/绿不稳（2026-12-23 实测红→绿）。
    monkeypatch.setattr(rf, 'wake_grace_state', lambda now=None: {
        'last_wake_at': '2026-12-10 05:55:00', 'seconds_since': 3 * 3600, 'error': ''})
    monkeypatch.setattr(rf, 'log_failure_evidence', lambda now=None: None)
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    monkeypatch.setattr(rf, 'github_state', lambda now=None, refresh=False: {'ok': True, 'http': 200, 'ms': 300, 'error': ''})
    state = tmp_path / 'state.json'
    monkeypatch.setattr(rf, 'STATE', state)
    monkeypatch.setattr(rf, 'DEFERRED', tmp_path / 'd.jsonl')
    monkeypatch.setattr(sys, 'argv', ['x', '--alert'])

    assert rf.main() == 0
    out = capsys.readouterr().out
    assert 'LLM Radar 异常' in out and '外部依赖' in out
    assert json.loads(state.read_text())['active'] is True


# ── 2026-12-13：长睡刚醒不算「采集器未运行」·deferred 有界 ────────────────

def _stub_env(rf, monkeypatch):
    monkeypatch.setattr(rf, 'log_failure_evidence', lambda now=None: None)
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    monkeypatch.setattr(rf, 'github_state',
                        lambda now=None, refresh=False: {'ok': True, 'http': 200, 'ms': 400, 'error': ''})


def test_sleep_break_true_only_for_recent_wake(rf, monkeypatch):
    """gap 超阈值 + 刚唤醒（30min）⇒ 判睡眠断采；唤醒 3h 或没睡 ⇒ 不判（照报未运行）。"""
    f, h = _facts(age=11.2)
    monkeypatch.setattr(rf, 'wake_grace_state',
                        lambda now=None: {'last_wake_at': '2026-12-10 08:25:00', 'seconds_since': 1800})
    assert rf.sleep_break_state(f, h, ['stale'], now=NOW)['sleep_break'] is True

    monkeypatch.setattr(rf, 'wake_grace_state',
                        lambda now=None: {'last_wake_at': '2026-12-10 05:55:00', 'seconds_since': 3 * 3600})
    assert rf.sleep_break_state(f, h, ['stale'], now=NOW)['sleep_break'] is False, '宽限 2h 外不许抑制'

    monkeypatch.setattr(rf, 'wake_grace_state', lambda now=None: {'last_wake_at': '', 'seconds_since': None})
    assert rf.sleep_break_state(f, h, ['stale'], now=NOW)['sleep_break'] is False, '读不到唤醒时刻不许猜'


def test_sleep_break_never_hides_failures(rf):
    """带 fails/degraded 的异常一律照报：睡眠宽限只解释「没跑」，不解释「跑失败」。"""
    f, h = _facts(fails=3)
    assert rf.sleep_break_state(f, h, ['stale', 'fails'], now=NOW)['sleep_break'] is False


def test_wake_grace_keeps_stdout_empty(rf, monkeypatch, tmp_path, capsys):
    """端到端：刚唤醒的长空档 ⇒ 空 stdout、不写 STATE、落一行「睡眠断采」deferred。"""
    monkeypatch.setattr(rf, 'STATE', tmp_path / 'state.json')
    monkeypatch.setattr(rf, 'DEFERRED', tmp_path / 'deferred.jsonl')
    monkeypatch.setattr(rf, 'snapshot_facts', lambda: _facts()[0])
    monkeypatch.setattr(rf, 'health_facts', lambda: _facts()[1])
    monkeypatch.setattr(rf, 'alert_reasons', lambda f, h: ['stale'])
    monkeypatch.setattr(rf, 'sleep_gate_state',
                        lambda now=None: {'suppressed': False, 'reason': '', 'detail': '',
                                          'asleep': False, 'lid_closed': False, 'locked': False})
    monkeypatch.setattr(rf, 'wake_grace_state',
                        lambda now=None: {'last_wake_at': '2026-12-10 08:25:00', 'seconds_since': 1800})
    monkeypatch.setattr(sys, 'argv', ['llm-radar-collect-report.py', '--alert'])
    assert rf.main() == 0
    assert capsys.readouterr().out.strip() == '', '刚唤醒不该发告警'
    assert not (tmp_path / 'state.json').exists(), '抑制不改 STATE'
    row = json.loads((tmp_path / 'deferred.jsonl').read_text(encoding='utf-8').splitlines()[-1])
    assert '睡眠断采' in row['reason'] and '空档' in row['detail']


def test_deferred_is_bounded(rf, monkeypatch, tmp_path):
    """deferred 不许无界增长：超上限留最新 1000 行，超 30 天的老行丢弃。"""
    path = tmp_path / 'deferred.jsonl'
    monkeypatch.setattr(rf, 'DEFERRED', path)
    rows = [json.dumps({'at': f'2026-12-{10 - (i // 500) % 3:02d} 09:{i % 60:02d}', 'reason': 'r'},
                       ensure_ascii=False) for i in range(1005)]
    rows.insert(0, json.dumps({'at': '2026-09-01 09:00', 'reason': 'ancient'}, ensure_ascii=False))
    path.write_text('\n'.join(rows) + '\n', encoding='utf-8')
    rf._trim_deferred(now=datetime(2026, 12, 13, 12, 0))
    kept = path.read_text(encoding='utf-8').splitlines()
    assert len(kept) == 1000, f'上限 1000，实际 {len(kept)}'
    assert 'ancient' not in kept[0], '过保留窗的老行应被丢弃'


def test_awake_gap_deducts_sleep(rf, monkeypatch):
    """过夜 11h 空档里 10.8h 是睡眠 ⇒ 醒着 gap 只有 0.2h，不许报「未运行」。"""
    monkeypatch.setattr(rf, 'log_failure_evidence', lambda now=None: None)
    monkeypatch.setattr(rf, 'proxy_state', lambda: '未运行（按需启动）')
    monkeypatch.setattr(rf, 'github_state',
                        lambda now=None, refresh=False: {'ok': True, 'http': 200, 'ms': 400, 'error': ''})
    monkeypatch.setattr(rf, 'sleep_hours_since', lambda h, now=None: 10.8)
    f, h = _facts(age=11.2)
    assert round(rf.awake_gap_hours(h, NOW), 1) == 0.4
    msg = rf.build_alert(f, h, ['stale'], now=NOW)
    assert '采集器未运行' not in msg, '睡眠时长要抵扣「未运行」判据'
    # 真正醒着 8h 才报
    monkeypatch.setattr(rf, 'sleep_hours_since', lambda h, now=None: 3.0)
    msg2 = rf.build_alert(f, h, ['stale'], now=NOW)
    assert '采集器未运行' in msg2 and '8.2h' in msg2


def test_asleep_hours_between_parses_pmset(rf, sg):
    """pmset Sleep→Wake 区间与窗口求交（合成日志，不依赖真机）。"""
    log = ("2026-12-15 22:56:00 +0800 Sleep   Entering Sleep state\n"
           "2026-12-16 09:42:00 +0800 Wake    DarkWake to FullWake\n")
    h = sg.asleep_hours_between(datetime(2026, 12, 15, 22, 0),
                                now=datetime(2026, 12, 16, 10, 0),
                                run=lambda cmd: log)
    assert 10.7 <= h <= 10.8, h
    assert sg.asleep_hours_between(datetime(2026, 12, 16, 10, 0),
                                   now=datetime(2026, 12, 16, 10, 30),
                                   run=lambda cmd: log) == 0.0
