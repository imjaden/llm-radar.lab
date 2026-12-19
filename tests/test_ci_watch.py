#!/usr/bin/env python3
"""CI 看护脚本的判据（2026-12-19 · 三区消息模板 v1.4）。

钉住五件容易回潮的事：
  ① 成功 / 进行中的 run 不出声、不触发任何 gh 写操作
  ② 重跑本身静默（自愈动作不推飞书）；间隔/次数闸有效
  ③ 重跑耗尽（2 次仍取消）⇒ 发一张「🔴 CI 看护」卡（只发一次）
  ④ 真测试红 ⇒ 不重跑、只发一张卡（三区结构 + 统计只认 FAILED/summary 行）、落 jsonl、二次静默
  ⑤ classify() 四态互斥 + parse_stats 不把 PASSED 行里的 error 当失败
"""
import importlib.util
import json
import os
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / 'scripts' / 'ci-watch.py'

FAIL_LOG = "\n".join([
    "test\tRun python3 -m pytest\t2026-12-19T06:56:10Z tests/test_alert_dispatch.py::test_ok PASSED [  1%]",
    "test\tRun python3 -m pytest\t2026-12-19T06:56:10Z tests/test_alert_dispatch.py::test_unclassified_error PASSED [  2%]",
    "test\tRun python3 -m pytest\t2026-12-19T06:57:07Z =================================== FAILURES ===================================",
    "test\tRun python3 -m pytest\t2026-12-19T06:57:07Z FAILED tests/test_twitter_cron.py::test_launch_failure_exits_1 - AssertionError",
    "test\tRun python3 -m pytest\t2026-12-19T06:57:07Z FAILED tests/test_twitter_cron.py::test_window_args_env_override - AssertionError",
    "test\tRun python3 -m pytest\t2026-12-19T06:57:07Z ===== 9 failed, 731 passed, 8 skipped, 2 deselected in 57.91s =====",
])


@pytest.fixture(autouse=True)
def _pin_tz():
    """标题栏/底部栏的时间是本机时区渲染（CST）；CI runner 是 UTC ⇒ 显式 pin，否则跨时区必红。"""
    old = os.environ.get('TZ')
    os.environ['TZ'] = 'Asia/Shanghai'
    time.tzset()
    yield
    if old is None:
        os.environ.pop('TZ', None)
    else:
        os.environ['TZ'] = old
    time.tzset()


@pytest.fixture(scope='module')
def cw():
    spec = importlib.util.spec_from_file_location('ci_watch_mod', WATCH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _run(rid=1001, sha='abc1234', status='completed', conclusion='failure',
         createdAt='2026-12-19T14:00:00Z', title='ci@tests: fix the runner'):
    return {'databaseId': rid, 'headSha': sha, 'status': status,
            'conclusion': conclusion, 'createdAt': createdAt,
            'displayTitle': title,
            'url': f'https://github.com/x/runs/{rid}'}


def _jobs(conclusion='cancelled', step_conclusion=None):
    steps = [{'conclusion': step_conclusion or 'success'}]
    return [{'conclusion': conclusion, 'steps': steps}]


@pytest.fixture
def env(cw, monkeypatch, tmp_path):
    """把 gh 调用全桩住；状态/失败账本指到临时目录。"""
    calls = {'rerun': [], 'log': []}
    jobs = {}

    monkeypatch.setattr(cw, 'STATE_FILE', tmp_path / 'state.json')
    monkeypatch.setattr(cw, 'FAILURES_FILE', tmp_path / 'ci-failures.jsonl')
    monkeypatch.setattr(cw, 'run_jobs', lambda rid, repo=None: jobs.get(rid, []))
    monkeypatch.setattr(cw, 'failed_log', lambda rid, repo=None: (calls['log'].append(rid) or FAIL_LOG))
    monkeypatch.setattr(cw, 'pages_conclusion', lambda sha, repo=None: 'success')
    monkeypatch.setattr(cw, 'rerun', lambda rid, repo=None: (calls['rerun'].append(rid) or (True, 'ok')))
    return {'calls': calls, 'jobs': jobs, 'tmp': tmp_path}


def test_success_and_pending_are_quiet(cw):
    """① 成功/进行中：无事件、无状态、无 gh 写操作。"""
    state = {'runs': {}, 'enabled_at': 1}
    events, state = cw.process([_run(conclusion='success'), _run(rid=2, status='in_progress')], state)
    assert events == []
    assert state['runs'] == {}


def test_runner_cancelled_reruns_silently(cw, env):
    """② runner 排队取消 ⇒ 重跑同一 run，重跑本身不产生消息。"""
    env['jobs']['1001'] = _jobs('cancelled')
    state = {'runs': {}, 'enabled_at': 1}
    events, state = cw.process([_run()], state, now=1_000_000)
    assert env['calls']['rerun'] == ['1001']
    assert state['runs']['1001']['attempts'] == 1
    assert events == []


def test_rerun_is_throttled_and_capped_then_reports(cw, env):
    """② ③ 间隔未到不重跑；耗尽 2 次后发一张「🔴 CI 看护」卡（只发一次）。"""
    env['jobs']['1001'] = _jobs('cancelled')
    state = {'runs': {}, 'enabled_at': 1}
    events, state = cw.process([_run()], state, now=1_000_000)      # 第 1 次重跑
    assert state['runs']['1001']['attempts'] == 1 and events == []
    events, state = cw.process([_run()], state, now=1_000_100)      # 间隔不足
    assert state['runs']['1001']['attempts'] == 1 and events == []
    events, state = cw.process([_run()], state, now=2_000_000)      # 第 2 次重跑
    assert state['runs']['1001']['attempts'] == 2 and events == []
    events, state = cw.process([_run()], state, now=2_000_100)      # 仍取消 → 发卡
    assert len(events) == 1
    card = events[0]
    assert card.startswith('**🔴 CI 看护・12-19 22:00**'), card   # CST 14:00Z → 22:00
    assert '自动重跑 2 次后仍失败' in card
    assert '**需要你配合**' in card and '来源：ops CI 看护（llm-radar-ci-watch）' in card
    events2, state = cw.process([_run()], state, now=2_000_200)     # 第二次静默
    assert events2 == []


def test_real_failure_card_matches_three_zone_and_is_sent_once(cw, env):
    """④ 真失败：不重跑、三区卡一张、落 jsonl、二次静默。"""
    env['jobs']['1001'] = _jobs('failure', step_conclusion='failure')
    state = {'runs': {}, 'enabled_at': 1}
    events, state = cw.process([_run()], state, now=2_000_000)
    assert env['calls']['rerun'] == []
    assert env['calls']['log'] == ['1001']
    card = events[0]
    lines = card.splitlines()
    assert lines[0] == '**🔴 CI 看护・12-19 22:00**'
    assert lines[1] == '---'
    assert lines[2] == '**结论**'
    assert '- LLM Radar 测试失败 9 项（731 通过）：涉及 tests/test_twitter_cron.py' in card
    assert '- 影响：测试闸门红；Pages 发布照常（已成功）' in card
    assert '**需要你配合**' in card
    assert '- 无需动作；由评审后提交修复（本卡只报不改代码）' in card
    assert '来源：ops CI 看护（llm-radar-ci-watch）' in card
    assert '备注：run 1001 · 提交 abc1234（ci@tests: fix the runner）' in card
    assert lines[-1] == '  自查 `gh run view 1001 --log-failed` · 明细 cache/records/ci-failures.jsonl'
    # 底部栏三字段连续，不被内容列表打断
    foot = lines[lines.index('---', lines.index('**需要你配合**')) + 1:]
    assert [l.split('：')[0] for l in foot[:3]] == ['来源', '时间', '备注']
    # 旧 bug 回归钉：PASSED 行里含 error 的用例不得进结论
    assert 'test_unclassified_error' not in card
    rows = [json.loads(x) for x in (env['tmp'] / 'ci-failures.jsonl').read_text().splitlines()]
    assert rows[0]['run_id'] == '1001' and 'FAILED' in rows[0]['log_tail']
    events2, state = cw.process([_run()], state, now=2_000_100)
    assert events2 == []
    assert env['calls']['log'] == ['1001']


def test_classify_and_parse_stats(cw):
    """⑤ 四态互斥 + 统计只认 FAILED / summary（PASSED 里的 error 不算）。"""
    assert cw.classify(_run(status='in_progress', conclusion=None), []) == 'pending'
    assert cw.classify(_run(conclusion='success'), []) == 'success'
    assert cw.classify(_run(conclusion='cancelled'), _jobs('cancelled')) == 'infra_cancelled'
    assert cw.classify(_run(), _jobs('failure', 'failure')) == 'failed'
    assert cw.classify(_run(conclusion='cancelled'), _jobs('cancelled', 'failure')) == 'failed'
    st = cw.parse_stats(FAIL_LOG)
    assert st['failed'] == 9 and st['passed'] == 731
    assert st['files'] == ['tests/test_twitter_cron.py']
