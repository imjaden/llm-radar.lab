#!/usr/bin/env python3
"""LLM Radar CI 看护：`LLM Radar Tests` 失败分诊 + runner 排队取消自动重跑。

背景（2026-12-19 实测）：
  · 近 30 天 4 次 `LLM Radar Tests` 失败，**全是 runner 排队超时被取消**
    （annotation: "The job was not acquired by Runner of type hosted"），
    一个测试步都没跑；真红（测试失败）只有 12-12 的两次。
  · 这类红不会自己消失，也不会有人去修：GitHub 只发一封 Run failed 邮件。

分诊口径（顺序固定）：
  1. `success` / `pending`                → 不动
  2. 全部 job `cancelled` 且无失败步       → **infra_cancelled**（runner 没拿到）
     → 自动 `gh run rerun <id>`，同一 run 最多 MAX_ATTEMPTS 次、间隔 ≥ RETRY_GAP_S
     （重跑同一 commit，不产生新提交，无需评审）
  3. 其余                                  → **failed**（真红）
     → 取 `gh run view <id> --log-failed` 尾部摘要，落 `cache/records/ci-failures.jsonl`
     → 只播报一次；**不自动改代码、不推送**（修复走 draft → review → push）

契约（no_agent cron）：
  · stdout 即消息正文：无事件 ⇒ 空输出 ⇒ 不投递
  · 退出码恒 0（rc≠0 会另发引擎级错误通知）
  · 状态文件 `cache/records/ci-watch-state.json`（gitignored）

用法：
  python3 scripts/ci-watch.py [--limit 20] [--dry-run] [--json]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / 'cache' / 'records' / 'ci-watch-state.json'
FAILURES_FILE = ROOT / 'cache' / 'records' / 'ci-failures.jsonl'

WORKFLOW = 'LLM Radar Tests'
DEFAULT_REPO = os.environ.get('LLM_RADAR_CI_REPO') or 'imjaden/llm-radar.lab'
MAX_ATTEMPTS = 2        # 同一 run 最多自动重跑次数
RETRY_GAP_S = 600       # 两次重跑最小间隔（秒）
LOG_TAIL = 3000         # ci-failures.jsonl 里保留的失败日志尾部字符数


# ── gh 封装（测试直接 monkeypatch 这些函数） ──────────────────────────────

def _gh(args, timeout=90):
    p = subprocess.run(['gh', *args], capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def list_runs(limit=20, repo=DEFAULT_REPO):
    rc, out, err = _gh(['run', 'list', '--repo', repo, '--workflow', WORKFLOW,
                        '--limit', str(limit), '--json',
                        'databaseId,headSha,status,conclusion,createdAt,url'])
    if rc != 0:
        raise RuntimeError(f'gh run list rc={rc}: {err.strip()[:200]}')
    return json.loads(out or '[]')


def run_jobs(run_id, repo=DEFAULT_REPO):
    rc, out, _ = _gh(['run', 'view', str(run_id), '--repo', repo, '--json', 'jobs'])
    if rc != 0:
        return []
    try:
        return json.loads(out or '{}').get('jobs') or []
    except ValueError:
        return []


def failed_log(run_id, repo=DEFAULT_REPO):
    rc, out, _ = _gh(['run', 'view', str(run_id), '--repo', repo, '--log-failed'], timeout=120)
    return (out if rc == 0 else '') or ''


def rerun(run_id, repo=DEFAULT_REPO):
    rc, out, err = _gh(['run', 'rerun', str(run_id), '--repo', repo])
    return rc == 0, (out or err).strip()[:200]


# ── 分诊 / 状态 ────────────────────────────────────────────────────────────

def classify(run, jobs):
    """→ success | pending | infra_cancelled | failed"""
    if run.get('status') != 'completed':
        return 'pending'
    if run.get('conclusion') == 'success':
        return 'success'
    jconcs = [j.get('conclusion') for j in (jobs or [])]
    step_failed = any(s.get('conclusion') == 'failure'
                      for j in (jobs or []) for s in (j.get('steps') or []))
    if jconcs and not step_failed and all(c == 'cancelled' for c in jconcs):
        return 'infra_cancelled'
    return 'failed'


def _parse_ts(text):
    """gh 的 createdAt（ISO8601，带 Z 或 +00:00）→ epoch 秒；坏值回 0。"""
    try:
        return datetime.fromisoformat(str(text).replace('Z', '+00:00')).timestamp()
    except (ValueError, TypeError):
        return 0.0


def load_state(path=None):
    p = Path(path or STATE_FILE)
    try:
        d = json.loads(p.read_text(encoding='utf-8'))
        if isinstance(d, dict) and isinstance(d.get('runs'), dict):
            return d
    except (OSError, ValueError):
        pass
    return {'runs': {}}


def save_state(state, path=None):
    p = Path(path or STATE_FILE)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding='utf-8')


def _record_failure(rec, log_text, path=None):
    p = Path(path or FAILURES_FILE)
    p.parent.mkdir(parents=True, exist_ok=True)
    row = {
        'at': datetime.now().isoformat(timespec='seconds'),
        'run_id': rec.get('run_id'), 'sha': rec.get('sha'),
        'url': rec.get('url'),
        'log_tail': (log_text or '')[-LOG_TAIL:],
    }
    with p.open('a', encoding='utf-8') as fh:
        fh.write(json.dumps(row, ensure_ascii=False) + '\n')


def process(runs, state, *, now=None, dry_run=False, repo=DEFAULT_REPO,
            state_path=None, failures_path=None):
    """处理一批 run → (events, state)。events 是给人看的一行行消息。"""
    now = time.time() if now is None else now
    state.setdefault('enabled_at', now)
    events = []
    for r in runs:
        rid = str(r.get('databaseId'))
        if r.get('status') != 'completed' or r.get('conclusion') == 'success':
            continue
        # 只处理「看护启用之后创建」的 run：启用前的历史失败留在原 runner 口径上，
        # 重跑会重新踩同一个坑（例如 macos-latest 排队），也会把旧邮件翻出来重播一遍
        if _parse_ts(r.get('createdAt')) < float(state.get('enabled_at') or 0):
            continue
        rec = state['runs'].setdefault(rid, {
            'run_id': rid, 'sha': (r.get('headSha') or '')[:7],
            'url': r.get('url') or '', 'attempts': 0, 'last_attempt_at': 0,
            'notified': False, 'first_seen': datetime.now().isoformat(timespec='seconds'),
        })
        rec['conclusion'] = r.get('conclusion')
        jobs = run_jobs(rid, repo)
        kind = classify(r, jobs)
        rec['kind'] = kind

        if kind == 'infra_cancelled':
            waited = now - float(rec.get('last_attempt_at') or 0)
            if rec.get('attempts', 0) >= MAX_ATTEMPTS:
                continue
            if rec.get('attempts', 0) and waited < RETRY_GAP_S:
                continue
            ok = True
            if not dry_run:
                ok, detail = rerun(rid, repo)
                if not ok:
                    events.append(f"🔴 LLM Radar Tests {rec['sha']} 自动重跑失败：{detail} · {rec['url']}")
                    rec['attempts'] = rec.get('attempts', 0) + 1
                    rec['last_attempt_at'] = now
                    continue
            rec['attempts'] = rec.get('attempts', 0) + 1
            rec['last_attempt_at'] = now
            events.append(
                f"🟡 LLM Radar Tests {rec['sha']} runner 排队取消 → 已自动重跑"
                f"（第 {rec['attempts']}/{MAX_ATTEMPTS} 次）· {rec['url']}")
        elif kind == 'failed':
            if rec.get('notified'):
                continue
            rec['notified'] = True
            detail = ''
            if not dry_run:
                log = failed_log(rid, repo)
                detail = _tail_summary(log)
                _record_failure(rec, log, failures_path)
            events.append(
                f"🔴 LLM Radar Tests {rec['sha']} 测试失败（未自动改代码）· "
                f"原因：{detail or '见日志'} · {rec['url']}")
    return events, state


def _tail_summary(log_text):
    """从 --log-failed 文本里挑出失败用例/断言行（最多 3 条）。"""
    picked = []
    for ln in (log_text or '').splitlines():
        s = ln.strip()
        if not s:
            continue
        low = s.lower()
        if ('failed ' in low or 'fail' == low[:4] or 'assert' in low
                or 'error' in low or 'short test summary' in low):
            s = s.replace('\t', ' ')[:180]
            if s not in picked:
                picked.append(s)
        if len(picked) >= 3:
            break
    return ' / '.join(picked)


def main(argv=None):
    ap = argparse.ArgumentParser(description='LLM Radar CI（LLM Radar Tests）看护')
    ap.add_argument('--limit', type=int, default=20, help='查看最近多少条 run（默认 20）')
    ap.add_argument('--repo', default=DEFAULT_REPO)
    ap.add_argument('--dry-run', action='store_true', help='只分诊不重跑/不落盘')
    ap.add_argument('--json', action='store_true', help='输出机器面 JSON（含 events）')
    args = ap.parse_args(argv)

    state = load_state()
    try:
        runs = list_runs(args.limit, args.repo)
    except Exception as exc:  # noqa: BLE001
        # 取不到 run 列表不报错（rc 恒 0），只写 stderr 便于排查
        sys.stderr.write(f'⚠️ ci-watch: 取 run 列表失败: {exc}\n')
        if args.json:
            print(json.dumps({'ok': False, 'error': str(exc), 'events': []}, ensure_ascii=False))
        return 0

    events, state = process(runs, state, dry_run=args.dry_run, repo=args.repo)
    if not args.dry_run:
        save_state(state)
    if args.json:
        print(json.dumps({'ok': True, 'events': events,
                          'runs_tracked': len(state.get('runs', {}))}, ensure_ascii=False))
    elif events:
        print('\n'.join(events))
    return 0


if __name__ == '__main__':
    # 唯一捕获点 (§11.1-1)：文案/退出码同源 cli_interrupt（§11.2），禁手抄第二份
    from cli_interrupt import emit  # 入口段内 import ⇒ 被 importlib 加载时零副作用

    try:
        sys.exit(main())
    except KeyboardInterrupt:
        emit('python3 scripts/ci-watch.py', sys.argv)
