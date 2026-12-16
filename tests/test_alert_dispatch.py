#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""告警分流（CL009）判据钉子。

设计红线（每条都可独立变红）：
1. 凭据类 1 次即报（不能等连败 3 次）；可自愈类按门槛（model/quota=2、network/other=3）。
2. **跃迁式**：首次出现发、升级为 critical 发、恢复发；同级在 dedupe 窗口内不重发。
3. 数据陈旧 / 源降级 / X 链路异常都能独立成条 —— 这些是「静默故障」的三条主通道。
4. `--dry-run` 不写状态、不调 osascript；发送失败不影响返回 0（best-effort）。
5. 采集器接线在 metrics 落盘之后（`_dispatch_alerts(metrics)`），且失败不冒泡。
"""
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

import llm_radar_alert as A  # noqa: E402

NOW = datetime(2026, 11, 12, 10, 0, 0)


def ts(hours_ago=0):
    return (NOW - timedelta(hours=hours_ago)).isoformat()


def healthy_metrics():
    return {'consecutive_fails': 0, 'last_error': None,
            'source_health': {'qbitai': {'consecutive_fails': 0}}}


def healthy_ts():
    return {'last_run_at': ts(0), 'last_run_status': 'success'}


# ---------- classify ----------

def test_auth_missing_reports_on_first_failure():
    m = {'consecutive_fails': 1, 'last_error': {'kind': 'auth_missing', 'at': ts(0)}}
    alerts = A.classify(m, healthy_ts(), now=NOW, x_health={})
    assert [a['kind'] for a in alerts] == ['auth_missing']
    assert alerts[0]['level'] == 'critical'
    assert 'DEEPSEEK_API_KEY' in alerts[0]['fix']


def test_network_waits_for_third_failure():
    for consec, expect in ((2, 0), (3, 1)):
        m = {'consecutive_fails': consec, 'last_error': {'kind': 'network', 'at': ts(0)}}
        alerts = A.classify(m, healthy_ts(), now=NOW, x_health={})
        assert len([a for a in alerts if a['kind'] == 'network']) == expect


def test_model_warns_from_second_failure():
    m = {'consecutive_fails': 2, 'last_error': {'kind': 'model', 'at': ts(0)}}
    alerts = A.classify(m, healthy_ts(), now=NOW, x_health={})
    assert [(a['kind'], a['level']) for a in alerts] == [('model', 'warning')]


def test_stale_data_is_critical_and_threshold_aware():
    # 2026-12-16：过期阈值由 6.5h 放宽到 36h（真源 config/llm-radar.yaml），
    # 故 7h 不再算过期；判据仍在「过阈值才报」这条线上。
    old = A.classify(healthy_metrics(), {'last_run_at': ts(37)}, now=NOW, x_health={})
    fresh = A.classify(healthy_metrics(), {'last_run_at': ts(1)}, now=NOW, x_health={})
    mid = A.classify(healthy_metrics(), {'last_run_at': ts(7)}, now=NOW, x_health={})
    assert [a['kind'] for a in old] == ['stale'] and old[0]['level'] == 'critical'
    assert fresh == [] and mid == []


def test_degraded_sources_are_reported_once():
    m = healthy_metrics()
    m['source_health'] = {'qbitai': {'consecutive_fails': 3}, 'jiqizhixin': {'consecutive_fails': 1}}
    alerts = A.classify(m, healthy_ts(), now=NOW, x_health={})
    assert [a['kind'] for a in alerts] == ['source_degraded']
    assert 'qbitai' in alerts[0]['text'] and 'jiqizhixin' not in alerts[0]['text']


def test_x_health_sidecar_reports_but_ignores_stale_sidecar():
    bad = A.classify(healthy_metrics(), healthy_ts(), now=NOW,
                     x_health={'status': 'page0', 'detail': 'page targets=0', 'at': ts(1)})
    old = A.classify(healthy_metrics(), healthy_ts(), now=NOW,
                     x_health={'status': 'page0', 'detail': 'page targets=0', 'at': ts(30)})
    assert [a['kind'] for a in bad] == ['x_health'] and bad[0]['level'] == 'critical'
    assert old == []


def test_healthy_state_produces_nothing():
    assert A.classify(healthy_metrics(), healthy_ts(), now=NOW, x_health={'status': 'ok'}) == []


# ---------- decide ----------

def test_first_alert_sends_then_dedupes_within_window():
    alerts = [{'level': 'warning', 'kind': 'quota', 'text': 't', 'fix': 'f'}]
    msgs1, st1 = A.decide(alerts, {}, now=NOW)
    msgs2, st2 = A.decide(alerts, st1, now=NOW + timedelta(hours=1))
    msgs3, _ = A.decide(alerts, st2, now=NOW + timedelta(hours=25))
    assert len(msgs1) == 1 and msgs2 == [] and len(msgs3) == 1


def test_escalation_to_critical_bypasses_window():
    warn = [{'level': 'warning', 'kind': 'model', 'text': 't', 'fix': 'f'}]
    crit = [{'level': 'critical', 'kind': 'model', 'text': 't2', 'fix': 'f'}]
    _, st = A.decide(warn, {}, now=NOW)
    msgs, st2 = A.decide(crit, st, now=NOW + timedelta(minutes=5))
    assert len(msgs) == 1 and msgs[0]['level'] == 'critical'
    assert st2['model']['level'] == 'critical'


def test_recovery_emits_receipt_and_clears_state():
    alerts = [{'level': 'critical', 'kind': 'auth', 'text': 't', 'fix': 'f'}]
    _, st = A.decide(alerts, {}, now=NOW)
    msgs, st2 = A.decide([], st, now=NOW + timedelta(minutes=30))
    assert len(msgs) == 1 and msgs[0]['level'] == 'info' and '已恢复' in msgs[0]['text']
    assert st2 == {}


def test_unclassified_error_is_not_silent_after_three_runs():
    m = {'consecutive_fails': 3, 'last_error': {'kind': 'other', 'at': ts(0)}}
    alerts = A.classify(m, healthy_ts(), now=NOW, x_health={})
    assert [a['kind'] for a in alerts] == ['other']


# ---------- check()/CLI ----------

def test_check_dry_run_sends_nothing_and_writes_no_state(tmp_path):
    sp = tmp_path / 'alert-state.json'
    m = {'consecutive_fails': 1, 'last_error': {'kind': 'auth', 'at': ts(0)}}
    res = A.check(state_path=sp, dry_run=True, now=NOW, channel='local',
                  metrics=m, ts_data=healthy_ts(), x_health={})
    assert len(res['messages']) == 1 and res['sent'] == 0
    assert not sp.exists(), 'dry-run 不得落状态（否则真故障会被永久去重掉）'


def test_check_persists_state_and_second_run_is_quiet(tmp_path):
    sp = tmp_path / 'alert-state.json'
    m = {'consecutive_fails': 1, 'last_error': {'kind': 'auth', 'at': ts(0)}}
    kw = dict(state_path=sp, now=NOW, channel='none', metrics=m,
              ts_data=healthy_ts(), x_health={})
    first = A.check(**kw)
    second = A.check(**kw)
    assert len(first['messages']) == 1 and second['messages'] == []
    saved = json.loads(sp.read_text(encoding='utf-8'))
    assert 'auth' in saved['kinds']


def test_cli_classify_json_envelope(capsys, monkeypatch, tmp_path):
    monkeypatch.setenv('LLM_RADAR_ALERT_STATE', str(tmp_path / 's.json'))
    assert A.main(['classify', '--json']) == 0
    out = capsys.readouterr().out.strip()
    env = json.loads(out)
    assert env['status'] == 'success' and 'alerts' in env['data']


def test_collector_wires_dispatch_after_metrics_write():
    src = (ROOT / 'llm-radar-collector.py').read_text(encoding='utf-8')
    i_metrics = src.index("metrics_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2))")
    i_call = src.index('self._dispatch_alerts(metrics)')
    assert i_call > i_metrics, '告警必须在 metrics 落盘之后判（否则读到上一轮）'
    body = src[src.index('def _dispatch_alerts'):]
    assert 'except Exception' in body, '告警失败不得冒泡到采集退出码'
    assert 'self._log_stream()' in body, '--json 模式下人类行必须走 stderr'


# ---------- 业务语言三槽（2026-12-09 定稿；痛点：通知里出现 `已恢复 x_health`）----------

ALL_KINDS = ['auth_missing', 'auth', 'model', 'quota', 'network', 'other',
             'stale', 'source_degraded', 'x_health']


def test_every_kind_has_business_copy_and_no_internal_token():
    """9 类判据都有业务文案；title/subtitle/message 三槽齐；内部 kind 不得进人读面。"""
    assert set(A.BUSINESS) == set(ALL_KINDS), 'BUSINESS 表必须覆盖 classify() 的全部 kind'
    for kind in ALL_KINDS:
        title, subtitle, text = A._present('critical', kind, '连败 3 轮')
        assert title.startswith('🔴 llm-radar · '), title
        assert subtitle and '连败 3 轮' in subtitle, '具体读数进 subtitle'
        assert text.startswith('影响：') and '下一步：' in text, text
        for slot in (title, subtitle, text):
            assert kind not in slot, f'内部标识符 {kind} 出现在人读文案: {slot}'
            assert '⇒' not in slot, '旧拼接符不得回潮'


def test_warning_and_critical_share_business_copy_but_differ_in_icon():
    t_warn, _, _ = A._present('warning', 'network')
    t_crit, _, _ = A._present('critical', 'network')
    assert t_warn.startswith('🟡 ') and t_crit.startswith('🔴 ')
    assert t_warn.split(' ', 1)[1] == t_crit.split(' ', 1)[1], '级别只换图标，不换对象名'


def test_recovery_copy_names_the_business_object():
    """痛点钉：恢复回执必须说清「哪个业务恢复了」，而不是回吐 kind。"""
    _, st = A.decide([{'level': 'critical', 'kind': 'x_health', 'text': 't', 'fix': 'f'}],
                     {}, now=NOW)
    msgs, st2 = A.decide([], st, now=NOW + timedelta(minutes=30))
    assert len(msgs) == 1
    m = msgs[0]
    assert m['level'] == 'info' and m['title'] == '🟢 llm-radar · 已恢复'
    assert '已恢复' in m['text'] and 'X 热点采集' in m['text']
    assert 'x_health' not in m['text'] and 'x_health' not in m['title']
    assert st2 == {}


def test_recovery_table_covers_every_kind():
    assert set(A.RECOVERY) == set(ALL_KINDS)
    for kind, line in A.RECOVERY.items():
        assert line.startswith('已恢复：'), line
        assert kind not in line, f'恢复文案不得含内部标识符: {line}'


def test_deliver_sends_subtitle_to_osascript(monkeypatch):
    """三槽必须真落到 osascript：subtitle 槽此前完全没用上。"""
    seen = {}

    class _R:
        returncode = 0

    def fake_run(argv, **kwargs):
        seen['argv'] = argv
        return _R()

    monkeypatch.setattr(A.subprocess, 'run', fake_run)
    msgs = [{'level': 'critical', 'kind': 'x_health',
             'title': '🔴 llm-radar · X 热点中断',
             'subtitle': 'X 采集链路异常 · 需人工',
             'text': '影响：X 热点板块停止更新 · 下一步：lr chrome --wait'}]
    assert A.deliver(msgs, channel='local') == 1
    script = seen['argv'][seen['argv'].index('-e') + 1]
    assert script.startswith('display notification "')
    assert 'with title "🔴 llm-radar · X 热点中断"' in script
    assert 'subtitle "X 采集链路异常 · 需人工"' in script
    assert '\n' not in script, 'AppleScript 字符串不能含裸换行'


def test_x_login_notification_uses_the_same_slot_caliber():
    """S2（X 登录墙）与 S1 同一命名空间，不再只有裸 title=llm-radar。"""
    src = (ROOT / 'scripts' / 'twitter-collector.py').read_text(encoding='utf-8')
    assert '🔐 llm-radar · X 登录失效' in src
    assert 'subtitle' in src
    assert 'title=llm-radar' not in src, '旧口径（裸 title）不得回潮'
