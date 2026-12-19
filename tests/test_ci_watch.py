#!/usr/bin/env python3
"""CI 看护脚本的判据（2026-12-19）。

钉住五件容易回潮的事：
  ① 成功 / 进行中的 run 不出声、不触发任何 gh 写操作
  ② runner 排队取消（job cancelled 且无失败步）⇒ 自动重跑同一 run，且有次数/间隔闸
  ③ 真测试红 ⇒ 不重跑、只播报一次、落 ci-failures.jsonl（log 尾部）
  ④ 已处理过的不重复播报；重跑次数到上限即停
  ⑤ classify() 四态互斥（success / pending / infra_cancelled / failed）
"""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WATCH = ROOT / 'scripts' / 'ci-watch.py'


@pytest.fixture(scope='module')
def cw():
    spec = importlib.util.spec_from_file_location('ci_watch_mod', WATCH)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _run(rid=1001, sha='abc1234', status='completed', conclusion='failure',
         createdAt='2026-12-19T14:00:00Z'):
    return {'databaseId': rid, 'headSha': sha, 'status': status,
            'conclusion': conclusion, 'createdAt': createdAt,
            'url': f'https://github.com/x/runs/{rid}'}


def _jobs(conclusion='cancelled', step_conclusion=None):
    steps = [{'conclusion': step_conclusion or 'success'}]
    return [{'conclusion': conclusion, 'steps': steps}]


@pytest.fixture
def env(cw, monkeypatch, tmp_path):
    """把 gh 调用全桩住；状态/失败账本指到临时目录。"""
    calls = {'rerun': [], 'log': []}

    monkeypatch.setattr(cw, 'STATE_FILE', tmp_path / 'state.json')
    monkeypatch.setattr(cw, 'FAILURES_FILE', tmp_path / 'ci-failures.jsonl')
    monkeypatch.setattr(cw, 'run_jobs', lambda rid, repo=None: JOBS.get(rid, []))
    monkeypatch.setattr(cw, 'failed_log', lambda rid, repo=None: (calls['log'].append(rid) or 'FAILED tests/test_x.py::test_y\nE   assert 1 == 2'))
    monkeypatch.setattr(cw, 'rerun', lambda rid, repo=None: (calls['rerun'].append(rid) or (True, 'ok')))
    JOBS = {}
    return {'calls': calls, 'jobs': JOBS, 'tmp': tmp_path}


def test_success_and_pending_are_quiet(cw):
    """① 成功/进行中：无事件、无状态、无 gh 写操作。"""
    state = {'runs': {}, 'enabled_at': 1}
    events, state = cw.process([_run(conclusion='success'), _run(rid=2, status='in_progress')], state)
    assert events == []
    assert state['runs'] == {}


def test_runner_cancelled_triggers_one_rerun(cw, env):
    """② runner 排队取消 ⇒ 重跑同一 run，事件写明第几次。"""
    env['jobs']['1001'] = _jobs('cancelled')
    state = {'runs': {}, 'enabled_at': 1}
    events, state = cw.process([_run()], state, now=1_000_000)
    assert env['calls']['rerun'] == ['1001']
    assert state['runs']['1001']['attempts'] == 1
    assert '已自动重跑' in events[0] and '第 1/2 次' in events[0]


def test_rerun_is_throttled_and_capped(cw, env):
    """④ 间隔未到 / 次数到上限 ⇒ 不再重跑。"""
    env['jobs']['1001'] = _jobs('cancelled')
    state = {'enabled_at': 1, 'runs': {'1001': {'run_id': '1001', 'sha': 'abc1234', 'attempts': 1,
                               'last_attempt_at': 1_000_000, 'notified': False}}}
    events, state = cw.process([_run()], state, now=1_000_100)   # 间隔不足
    assert events == [] and env['calls']['rerun'] == []
    state['runs']['1001']['attempts'] = 2
    state['runs']['1001']['last_attempt_at'] = 0
    events, state = cw.process([_run()], state, now=5_000_000)   # 次数已满
    assert events == [] and env['calls']['rerun'] == []


def test_real_failure_is_reported_once_and_recorded(cw, env):
    """③ 真失败：不重跑、播报一次、写 ci-failures.jsonl；第二次静默。"""
    env['jobs']['1001'] = _jobs('failure', step_conclusion='failure')
    state = {'runs': {}, 'enabled_at': 1}
    events, state = cw.process([_run()], state, now=1_000_000)
    assert env['calls']['rerun'] == []
    assert env['calls']['log'] == ['1001']
    assert '测试失败' in events[0] and 'test_x' in events[0]
    rows = [json.loads(x) for x in (env['tmp'] / 'ci-failures.jsonl').read_text().splitlines()]
    assert rows[0]['run_id'] == '1001' and 'FAILED' in rows[0]['log_tail']
    events2, state = cw.process([_run()], state, now=1_000_100)
    assert events2 == []
    assert env['calls']['log'] == ['1001']


def test_classify_matrix(cw):
    """⑤ 四态互斥。"""
    assert cw.classify(_run(status='in_progress', conclusion=None), []) == 'pending'
    assert cw.classify(_run(conclusion='success'), []) == 'success'
    assert cw.classify(_run(conclusion='cancelled'), _jobs('cancelled')) == 'infra_cancelled'
    assert cw.classify(_run(), _jobs('failure', 'failure')) == 'failed'
    # 有失败步但 job 标 cancelled：不是「没拿到 runner」，按真失败走
    assert cw.classify(_run(conclusion='cancelled'), _jobs('cancelled', 'failure')) == 'failed'
