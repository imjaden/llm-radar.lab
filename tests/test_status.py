"""Test `lr status` checkpoint protocol: 四态评估 + 边界 + fixture 隔离 (RIG-4/O-4).

status 读取统一走 self.project_root 派生路径; fixture 将 project_root patch 到 tmp_path
并预置 timestamp.json / data/metrics.json / data/snapshot.json 三文件,
绝不触碰真实项目根。
"""
import json
import re
import subprocess
from datetime import date, datetime, time, timedelta

import pytest

from conftest import import_collector

EMOJI_RE = re.compile(r'[🟢🟡🔴ℹ️✅❌]')

# 固定「评测时刻」= 今日 16:00 (本地)。陈旧度判定点与时刻强相关, 测试必须锚定 now,
# 否则用例结果随「几点跑测试」漂移 (夜间/早晨会落在判定点之前)。
NOW = datetime.combine(date.today(), time(16, 0))


def _check(result, label):
    """按 label 取 checks 项 —— 别再写 checks[-1]：末尾会继续追加新判据（P2 的「X 登录」就是第 7 项）。"""
    return next(c for c in result['checks'] if c['label'] == label)



def _at(hh, mm=0, days_ago=0):
    return datetime.combine(date.today() - timedelta(days=days_ago), time(hh, mm))


@pytest.fixture
def status_env(tmp_path):
    """隔离 status 环境: project_root → tmp_path + 预置三数据文件 + 返回 (collector, mod)."""
    mod = import_collector()
    c = mod.LLMRadarCollector()
    c.api_key = 'test-key'
    c._skip_push = True
    for m in ('_print_ok', '_print_err', '_print_info', '_print_warn'):
        setattr(c, m, lambda msg: None)

    # RIG-4: project_root → tmp_path; O-4 防御性同步 patch data_dir/snapshot_path
    c.project_root = tmp_path
    c.data_dir = tmp_path / 'data'
    c.snapshot_path = tmp_path / 'data' / 'snapshot.json'

    data_dir = tmp_path / 'data'
    data_dir.mkdir()

    # 默认健康态: 1h 前成功运行 (相对 NOW, 保证判定点已过)
    _write_timestamp(tmp_path, hours_ago=1, status='success', now=NOW)
    _write_metrics(data_dir, consec_fails=0,
                   run_history=[{'time': (NOW - timedelta(hours=1)).isoformat(), 'success': True}])
    _write_snapshot(data_dir)

    return c, mod


def _write_timestamp(tmp_path, hours_ago=1, status='success', last_run_at=None, now=None):
    base = now or datetime.now()
    ts = {
        'last_run_at': last_run_at or (base - timedelta(hours=hours_ago)).isoformat(),
        'last_run_status': status,
        'entity_count': 10,
    }
    (tmp_path / 'timestamp.json').write_text(json.dumps(ts), encoding='utf-8')


def _write_metrics(data_dir, consec_fails=0, run_history=None, last_error=None):
    payload = {'consecutive_fails': consec_fails}
    if run_history is not None:
        payload['run_history'] = run_history
    if last_error is not None:
        payload['last_error'] = last_error
    (data_dir / 'metrics.json').write_text(json.dumps(payload), encoding='utf-8')


def _write_snapshot(data_dir):
    snapshot = {
        'providers': [{'id': f'p{i}'} for i in range(5)],
        'people': [{'id': f'pe{i}'} for i in range(3)],
        'tools': [],
        'llms': [],
        'hotspots': [],
        'stats': {},
    }
    (data_dir / 'snapshot.json').write_text(json.dumps(snapshot), encoding='utf-8')


def _run_status(c, mod, json_mode=False, now=NOW):
    c._git_run = lambda *a, **kw: subprocess.CompletedProcess(['git'], 128, '', 'not a repo')
    return c.status(json_mode=json_mode, now=now)


class TestStatusOk:
    def test_seven_fields_json(self, status_env):
        c, mod = status_env
        result = _run_status(c, mod, json_mode=True)
        assert set(result) == {'id', 'label', 'status', 'icon', 'message', 'checks', 'actions'}
        assert result['id'] == 'llm-radar'
        assert result['status'] in ('ok', 'warning', 'critical', 'info')

    def test_ok_state(self, status_env):
        c, mod = status_env
        result = _run_status(c, mod)
        assert result['status'] == 'ok'
        assert result['icon'] == '🟢'
        assert result['message'].startswith('数据新鲜')
        assert not EMOJI_RE.search(result['message'])

    def test_ok_checks(self, status_env):
        c, mod = status_env
        result = _run_status(c, mod)
        labels = [ch['label'] for ch in result['checks']]
        assert labels == ['数据日期', '实体数', '质量门禁', 'Git 同步', '热点数', '外部依赖', 'X 登录', '驱动一致性']
        # 实体数: 5 providers + 3 people = 8
        entity_check = result['checks'][1]
        assert entity_check['value'] == '8 (5/3/0/0/0)'
        assert entity_check['status'] == 'info'
        # 质量门禁 success
        assert result['checks'][2]['value'] == 'success'
        assert result['checks'][2]['status'] == 'ok'
        # Git: 非 git 仓库 → n/a info (不升级状态)
        assert result['checks'][3]['value'] == 'n/a'
        assert result['checks'][3]['status'] == 'info'
        # 热点数: 空 snapshot hotspots → 0 条 warning (LLM-RADAR-CL005)
        assert result['checks'][4]['label'] == '热点数'
        assert result['checks'][4]['value'] == '0 条'
        assert result['checks'][4]['status'] == 'warning'
        # 热点数 warning 不影响主 status (仍 ok)
        assert result['status'] == 'ok'

    def test_actions_present(self, status_env):
        c, mod = status_env
        result = _run_status(c, mod)
        assert len(result['actions']) >= 1
        assert result['actions'][0]['cmd'] == 'lr run --force'

    def test_remediation_tail_warning(self, status_env):
        """daily-checker 2026-12-23 转交: warning 的 message 尾部带处置出口, 与 actions 同源"""
        c, mod = status_env
        _write_timestamp(c.project_root, hours_ago=mod.STALE_HOURS + 2, now=NOW)
        _write_metrics(c.project_root / 'data', run_history=[
            {'time': (NOW - timedelta(hours=mod.STALE_HOURS + 2)).isoformat(), 'success': True}])
        result = _run_status(c, mod)
        assert result['status'] == 'warning'
        assert result['message'].endswith(f" · 处置: {result['actions'][0]['cmd']}")
        assert not EMOJI_RE.search(result['message'])
        assert len(result['message']) <= 300

    def test_remediation_tail_critical(self, status_env):
        c, mod = status_env
        _write_metrics(c.project_root / 'data', consec_fails=5)
        result = _run_status(c, mod)
        assert result['status'] == 'critical'
        assert result['message'] == '连续失败 5 次 · 处置: lr run --force'

    def test_remediation_tail_absent_on_ok(self, status_env):
        c, mod = status_env
        result = _run_status(c, mod)
        assert result['status'] == 'ok'
        assert '处置' not in result['message']


class TestStatusStates:
    def test_warning_stale(self, status_env):
        """7h < age <= 48h → warning"""
        c, mod = status_env
        _write_timestamp(c.project_root, hours_ago=mod.STALE_HOURS + 2, now=NOW)
        _write_metrics(c.project_root / 'data', run_history=[
            {'time': (NOW - timedelta(hours=mod.STALE_HOURS + 2)).isoformat(), 'success': True}])
        result = _run_status(c, mod)
        assert result['status'] == 'warning'
        assert result['icon'] == '🟡'
        assert '数据偏旧' in result['message']

    def test_critical_old(self, status_env):
        """age > 48h → critical"""
        c, mod = status_env
        _write_timestamp(c.project_root, hours_ago=mod.CRITICAL_HOURS + 2, now=NOW)
        _write_metrics(c.project_root / 'data', run_history=[
            {'time': (NOW - timedelta(hours=mod.CRITICAL_HOURS + 2)).isoformat(), 'success': True}])
        result = _run_status(c, mod)
        assert result['status'] == 'critical'
        assert result['icon'] == '🔴'
        assert '数据过期' in result['message']

    def test_critical_snapshot_missing_no_exception(self, status_env):
        """验收 #3: 无 snapshot → critical 不抛异常"""
        c, mod = status_env
        (c.project_root / 'data' / 'snapshot.json').unlink()
        result = _run_status(c, mod)
        assert result['status'] == 'critical'
        assert result['icon'] == '🔴'
        assert '快照缺失' in result['message']

    def test_critical_timestamp_missing(self, status_env):
        c, mod = status_env
        (c.project_root / 'timestamp.json').unlink()
        result = _run_status(c, mod)
        assert result['status'] == 'critical'
        assert '数据缺失' in result['message']

    def test_critical_consecutive_fails(self, status_env):
        """全局 consecutive_fails >= 3 → critical (run 级)"""
        c, mod = status_env
        _write_metrics(c.project_root / 'data', consec_fails=5)
        result = _run_status(c, mod)
        assert result['status'] == 'critical'
        assert '连续失败 5 次' in result['message']

    def test_consecutive_fails_below_threshold_ok(self, status_env):
        """consecutive_fails = 2 (< 3) 不升级"""
        c, mod = status_env
        _write_metrics(c.project_root / 'data', consec_fails=2)
        result = _run_status(c, mod)
        assert result['status'] == 'ok'

    def test_warning_quality_failed(self, status_env):
        c, mod = status_env
        _write_timestamp(c.project_root, hours_ago=1, status='failed',
                         last_run_at=(NOW - timedelta(hours=1)).isoformat())
        # 覆盖写入带 last_run_detail
        ts_path = c.project_root / 'timestamp.json'
        ts = json.loads(ts_path.read_text(encoding='utf-8'))
        ts['last_run_detail'] = '事件中位数新鲜度 200h > 168h'
        ts_path.write_text(json.dumps(ts), encoding='utf-8')
        result = _run_status(c, mod)
        assert result['status'] == 'warning'
        assert result['icon'] == '🟡'
        assert '质量门禁失败' in result['message']

    def _init_repo(self, tmp_path):
        subprocess.run(['git', 'init', '-q', '-b', 'main'], cwd=tmp_path, check=True)
        subprocess.run(['git', 'config', 'user.name', 'test'], cwd=tmp_path, check=True)
        subprocess.run(['git', 'config', 'user.email', 'test@test'], cwd=tmp_path, check=True)

    def _commit(self, tmp_path, name, msg):
        (tmp_path / name).write_text(msg)
        subprocess.run(['git', 'add', '-A'], cwd=tmp_path, check=True)
        subprocess.run(['git', 'commit', '-qm', msg], cwd=tmp_path, check=True)
        return subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=tmp_path, check=True,
                              capture_output=True, text=True).stdout.strip()

    def test_git_ahead_only_is_pending_push_not_warning(self, status_env, tmp_path):
        """仅本地领先 = 待推（正常中间态）⇒ 不得把整体状态升级成 warning。

        2026-11-06 踩过: 刚 commit 未推时 lr status 恒 `Git 分叉 1 ahead`，把「等 auto-push」
        误报成故障；真分叉/落后才该 warning。
        """
        c, mod = status_env
        self._init_repo(tmp_path)
        self._commit(tmp_path, 'f.txt', 'c1')
        self._commit(tmp_path, 'f2.txt', 'c2')
        subprocess.run(['git', 'update-ref', 'refs/remotes/origin/main', 'HEAD~1'],
                       cwd=tmp_path, check=True)

        result = c.status(now=NOW)   # 固定判定时刻: 墙上时钟会让「未到判定点」抢走 message
        assert result['status'] == 'ok', '仅待推不得升级主状态'
        git_check = [ch for ch in result['checks'] if ch['label'] == 'Git 同步'][0]
        assert git_check['value'] == '1 ahead / 0 behind（待推）'
        assert git_check['status'] == 'info'

    def test_git_behind_only_is_warning(self, status_env, tmp_path):
        """落后远端 ⇒ warning，文案点出「待同步」而不是「分叉」。"""
        c, mod = status_env
        self._init_repo(tmp_path)
        self._commit(tmp_path, 'f.txt', 'c1')
        head2 = self._commit(tmp_path, 'f2.txt', 'c2')
        subprocess.run(['git', 'reset', '--hard', 'HEAD~1'], cwd=tmp_path, check=True)
        subprocess.run(['git', 'update-ref', 'refs/remotes/origin/main', head2],
                       cwd=tmp_path, check=True)

        result = c.status(now=NOW)   # 固定判定时刻: 墙上时钟会让「未到判定点」抢走 message
        assert result['status'] == 'warning'
        assert 'Git 落后远端 1 笔' in result['message']
        git_check = [ch for ch in result['checks'] if ch['label'] == 'Git 同步'][0]
        assert git_check['value'] == '0 ahead / 1 behind'

    def test_git_pure_fork_is_warning(self, status_env, tmp_path):
        """双向各有提交 = 真分叉 ⇒ warning + 双计数。"""
        c, mod = status_env
        self._init_repo(tmp_path)
        self._commit(tmp_path, 'f.txt', 'c1')
        subprocess.run(['git', 'checkout', '-q', '-b', 'other'], cwd=tmp_path, check=True)
        other_head = self._commit(tmp_path, 'f2.txt', 'c2')
        subprocess.run(['git', 'checkout', '-q', 'main'], cwd=tmp_path, check=True)
        self._commit(tmp_path, 'f3.txt', 'c3')
        subprocess.run(['git', 'update-ref', 'refs/remotes/origin/main', other_head],
                       cwd=tmp_path, check=True)

        result = c.status(now=NOW)   # 固定判定时刻: 墙上时钟会让「未到判定点」抢走 message
        assert result['status'] == 'warning'
        assert 'Git 分叉 1 ahead / 1 behind' in result['message']
        git_check = [ch for ch in result['checks'] if ch['label'] == 'Git 同步'][0]
        assert git_check['value'] == '1 ahead / 1 behind'
        assert git_check['status'] == 'warning'

    def test_git_no_fetch(self, status_env):
        """status 不触发 git fetch (全只读约束)"""
        c, mod = status_env
        calls = []

        def fake_git(*args, **kw):
            calls.append(args)
            return subprocess.CompletedProcess(['git'], 128, '', 'not a repo')

        c._git_run = fake_git
        c.status()
        assert not any(a[0] == 'fetch' for a in calls)
        assert not any(a[0] == 'pull' for a in calls)


class TestStatusBoundary:
    def test_boundary_just_below_stale_ok(self, status_env):
        """age 略低于 STALE_HOURS → ok (严格 > 才 warning)"""
        c, mod = status_env
        _write_timestamp(c.project_root, last_run_at=(
            NOW - timedelta(hours=mod.STALE_HOURS - 0.1)).isoformat())
        result = _run_status(c, mod)
        assert result['status'] == 'ok'

    def test_boundary_just_below_critical_warning(self, status_env):
        """age 略低于 CRITICAL_HOURS → warning (严格 > 才 critical)"""
        c, mod = status_env
        _write_timestamp(c.project_root, last_run_at=(
            NOW - timedelta(hours=mod.CRITICAL_HOURS - 0.1)).isoformat())
        result = _run_status(c, mod)
        assert result['status'] == 'warning'

    def test_unparseable_timestamp_critical(self, status_env):
        c, mod = status_env
        _write_timestamp(c.project_root, last_run_at='not-a-date')
        result = _run_status(c, mod)
        assert result['status'] == 'critical'


class TestStatusOutput:
    def test_text_single_line_no_emoji(self, status_env, capsys):
        c, mod = status_env
        _run_status(c, mod, json_mode=False)
        out = capsys.readouterr().out
        assert out.startswith('LLM Radar: ')
        assert not EMOJI_RE.search(out)
        assert '| 质量 success' in out

    def test_json_pure_stdout(self, status_env, capsys):
        c, mod = status_env
        _run_status(c, mod, json_mode=True)
        out = capsys.readouterr().out
        data = json.loads(out)  # stdout 必须纯 JSON
        assert data['status'] in ('ok', 'warning', 'critical', 'info')


class TestStalenessJudgePoint:
    """跨仓需求 (crossrepo-llm-radar-staleness / DAILY-CHECKER-CL191):
    陈旧度按「当日首采 + 宽限」/「应到时刻 09:40 + 宽限」判定, 跨夜合盖不再误报。"""

    def test_morning_query_after_yesterday_run_is_not_warning(self, status_env):
        """验收 1: 昨日 19:33 采到、今天 07:42 查询 ⇒ 不得 warning (原误报场景)。"""
        c, mod = status_env
        last = _at(19, 33, days_ago=1)
        _write_timestamp(c.project_root, last_run_at=last.isoformat())
        _write_metrics(c.project_root / 'data', run_history=[{'time': last.isoformat(), 'success': True}])
        result = _run_status(c, mod, now=_at(7, 42))
        assert result['status'] == 'ok', result['message']
        assert '今日待首采' in result['message']
        assert '判定点 10:10' in result['message'], result['message']
        assert '偏旧' not in result['message']

    def test_ok_right_after_first_success(self, status_env):
        """验收 2: 今天 09:00 首采、09:15 查询 (判定点 09:30 未到) ⇒ ok。"""
        c, mod = status_env
        first = _at(9, 0)
        _write_timestamp(c.project_root, last_run_at=first.isoformat())
        _write_metrics(c.project_root / 'data', run_history=[{'time': first.isoformat(), 'success': True}])
        result = _run_status(c, mod, now=_at(9, 15))
        assert result['status'] == 'ok'
        assert '今日首采 09:00' in result['message'] and '判定点 09:30' in result['message']

    def test_warning_after_judge_point_when_truly_stale(self, status_env):
        """验收 3: 今天 09:00 首采、22:00 查询 (age 13h > 12h) ⇒ warning。"""
        c, mod = status_env
        first = _at(9, 0)
        _write_timestamp(c.project_root, last_run_at=first.isoformat())
        _write_metrics(c.project_root / 'data', run_history=[{'time': first.isoformat(), 'success': True}])
        result = _run_status(c, mod, now=_at(22, 0))
        assert result['status'] == 'warning'
        assert '数据偏旧' in result['message']

    def test_critical_after_two_days_without_collection(self, status_env):
        """验收 4: 连续多日无采集 ⇒ critical。"""
        c, mod = status_env
        last = _at(19, 33, days_ago=3)
        _write_timestamp(c.project_root, last_run_at=last.isoformat())
        _write_metrics(c.project_root / 'data', run_history=[{'time': last.isoformat(), 'success': True}])
        result = _run_status(c, mod, now=_at(11, 0))
        assert result['status'] == 'critical'
        assert '数据过期' in result['message']

    def test_critical_override_before_judge_point(self, status_env):
        """>48h 不受判定点保护: 凌晨 03:00 也要报 critical (不能因安静窗口掩盖两天未采)。"""
        c, mod = status_env
        last = _at(19, 33, days_ago=3)
        _write_timestamp(c.project_root, last_run_at=last.isoformat())
        _write_metrics(c.project_root / 'data', run_history=[{'time': last.isoformat(), 'success': True}])
        result = _run_status(c, mod, now=_at(3, 0))
        assert result['status'] == 'critical'

    def test_first_success_falls_back_to_timestamp(self, status_env):
        """run_history 缺失/被裁剪 ⇒ 回退 timestamp.json 的 last_run_at (须 success)。"""
        c, mod = status_env
        first = _at(9, 0)
        _write_timestamp(c.project_root, last_run_at=first.isoformat())
        _write_metrics(c.project_root / 'data')          # 无 run_history
        assert mod.first_success_today(NOW, {'consecutive_fails': 0},
                                       {'last_run_at': first.isoformat(),
                                        'last_run_status': 'success'}) == first
        # failed 的运行不算「首采」
        assert mod.first_success_today(NOW, {}, {'last_run_at': first.isoformat(),
                                                'last_run_status': 'failed'}) is None

    def test_invalid_first_slot_env_falls_back_to_0940(self, status_env, monkeypatch):
        c, mod = status_env
        monkeypatch.setattr(mod, 'FIRST_SLOT_TODAY', 'not-a-time')
        assert mod.staleness_judge_point(_at(8, 0), None) == _at(10, 10)
        monkeypatch.setattr(mod, 'FIRST_SLOT_TODAY', '25:99')
        assert mod.staleness_judge_point(_at(8, 0), None) == _at(10, 10)

    def test_grace_minutes_env(self, status_env, monkeypatch):
        c, mod = status_env
        monkeypatch.setattr(mod, 'STALENESS_GRACE_MIN', 0)
        assert mod.staleness_judge_point(_at(8, 0), None) == _at(9, 40)
        assert mod.staleness_judge_point(_at(8, 0), _at(7, 0)) == _at(7, 0)

    def test_future_timestamp_is_clamped_not_negative(self, status_env):
        """时钟偏移: last_run_at 晚于 now ⇒ age 计 0h, 不出现「-0.7h 前」。"""
        c, mod = status_env
        _write_timestamp(c.project_root, last_run_at=_at(12, 0).isoformat())
        _write_metrics(c.project_root / 'data',
                       run_history=[{'time': _at(12, 0).isoformat(), 'success': True}])
        result = _run_status(c, mod, now=_at(10, 0))
        assert result['status'] == 'ok'
        assert '-' not in result['message'], result['message']


class TestExternalDependencyCheck:
    """S2: `外部依赖` check 必须能在「连败 <3 次、数据还没变陈旧」时就点出凭据失效。

    反例判据(判别力): 同样的数据状态下, 去掉 metrics.last_error ⇒ 结论回到 ok/连败文案,
    证明该 check 不是靠别的东西顺带变红的。
    """

    def _with_error(self, c, kind, at=None, fails=1):
        _write_metrics(c.project_root / 'data', consec_fails=fails,
                       run_history=[{'time': (NOW - timedelta(hours=1)).isoformat(), 'success': True}],
                       last_error={'kind': kind, 'at': at or (NOW - timedelta(minutes=10)).strftime('%Y-%m-%d %H:%M:%S'),
                                   'detail': 'redacted'})

    def test_auth_failure_is_critical_without_3_fails(self, status_env):
        c, mod = status_env
        self._with_error(c, 'auth', fails=1)
        result = _run_status(c, mod)
        assert result['status'] == 'critical'
        assert result['message'].startswith('DeepSeek 鉴权失败'), result['message']
        dep = _check(result, '外部依赖')
        assert (dep['label'], dep['value'], dep['status']) == ('外部依赖', 'auth fail', 'critical')
        assert not EMOJI_RE.search(result['message'])

    def test_auth_missing_reports_no_key(self, status_env):
        c, mod = status_env
        self._with_error(c, 'auth_missing', fails=1)
        result = _run_status(c, mod)
        assert result['status'] == 'critical'
        assert 'DEEPSEEK_API_KEY 未配置' in result['message']
        assert _check(result, '外部依赖')['value'] == 'no key'

    def test_missing_key_in_process_is_not_a_fault(self, status_env):
        """判别力反例: daily-checker 用无 key 的最小 env 调 `lr status`, 不得因此判红。

        只有「最近一轮 run 留下 auth_missing 留痕」才算配置缺失。
        """
        c, mod = status_env
        c.api_key = ''
        result = _run_status(c, mod)
        assert result['status'] == 'ok', result['message']
        assert _check(result, '外部依赖') == {'label': '外部依赖', 'value': 'ok', 'status': 'ok'}

    def test_model_failure_is_warning(self, status_env):
        c, mod = status_env
        self._with_error(c, 'model', fails=1)
        result = _run_status(c, mod)
        assert result['status'] == 'warning'
        assert result['message'].startswith('DeepSeek 模型不可用')
        assert _check(result, '外部依赖')['status'] == 'warning'

    def test_network_failure_is_warning(self, status_env):
        c, mod = status_env
        self._with_error(c, 'network', fails=1)
        result = _run_status(c, mod)
        assert result['status'] == 'warning'
        assert _check(result, '外部依赖')['value'] == 'network fail'

    def test_non_dependency_kind_keeps_dep_ok(self, status_env):
        """fetch/parse 类失败不冒充「外部依赖」故障（避免把抓取问题说成 key 问题）。"""
        c, mod = status_env
        self._with_error(c, 'fetch', fails=1)
        result = _run_status(c, mod)
        assert _check(result, '外部依赖') == {'label': '外部依赖', 'value': 'ok', 'status': 'ok'}

    def test_no_last_error_is_ok(self, status_env):
        """判别力反例: 同一份健康数据里没有 last_error ⇒ 外部依赖 ok、主状态 ok。"""
        c, mod = status_env
        result = _run_status(c, mod)
        assert _check(result, '外部依赖') == {'label': '外部依赖', 'value': 'ok', 'status': 'ok'}
        assert result['status'] == 'ok'


class TestRunForceThrottle:
    def test_force_bypasses_6h_throttle(self, status_env):
        """验收 #4: run --force 绕过 6h 节流 (_think force=True)

        用 status_env 隔离 (tmp_path), 绝不写真实 data/metrics.json。
        """
        c, mod = status_env
        metrics_path = c.project_root / 'data' / 'metrics.json'
        metrics_path.write_text(json.dumps({
            'last_success_time': (datetime.now() - timedelta(hours=1)).isoformat(),
            'consecutive_fails': 0,
        }), encoding='utf-8')

        # 无 force → 节流拦截 (上次成功 < 6h)
        assert c._think(force=False) is False
        # force=True → 绕过
        assert c._think(force=True) is True
