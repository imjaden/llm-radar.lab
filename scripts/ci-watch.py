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
       （重跑同一 commit，不产生新提交，无需评审）；**重跑本身静默**（自愈动作不推飞书），
       只有 MAX_ATTEMPTS 次仍取消才发一张卡
  3. 其余                                  → **failed**（真红）
     → 取 `gh run view <id> --log-failed` 摘要，落 `cache/records/ci-failures.jsonl`
     → 发一张三区卡（只报一次）；**不自动改代码、不推送**（修复走 draft → review → push）

飞书消息模板（统一三区，v1.4）：标题栏 `**🔴 CI 看护・MM-DD HH:MM**` / 内容体
（结论 / 需要你配合）/ 底部栏（来源 / 时间 / 备注，续行缩进两空格）。
首行固定前缀 `🔴 CI 看护` 是机器归因键 → 需在 hermes-manager 模板表登记 TPL-CI-WATCH。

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
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / 'cache' / 'records' / 'ci-watch-state.json'
FAILURES_FILE = ROOT / 'cache' / 'records' / 'ci-failures.jsonl'

WORKFLOW = 'LLM Radar Tests'
PAGES_WORKFLOW = 'pages build and deployment'
DEFAULT_REPO = os.environ.get('LLM_RADAR_CI_REPO') or 'imjaden/llm-radar.lab'
MAX_ATTEMPTS = 2        # 同一 run 最多自动重跑次数
RETRY_GAP_S = 600       # 两次重跑最小间隔（秒）
LOG_TAIL = 3000         # ci-failures.jsonl 里保留的失败日志尾部字符数
SOURCE = 'ops CI 看护（llm-radar-ci-watch）'
TITLE_PREFIX = '🔴 CI 看护'


# ── gh 封装（测试直接 monkeypatch 这些函数） ──────────────────────────────

def _gh(args, timeout=90):
    p = subprocess.run(['gh', *args], capture_output=True, text=True, timeout=timeout)
    return p.returncode, p.stdout, p.stderr


def list_runs(limit=20, repo=DEFAULT_REPO):
    rc, out, err = _gh(['run', 'list', '--repo', repo, '--workflow', WORKFLOW,
                        '--limit', str(limit), '--json',
                        'databaseId,headSha,status,conclusion,createdAt,url,displayTitle'])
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


def pages_conclusion(sha, repo=DEFAULT_REPO):
    """同提交的 Pages 发布结论（success/failure/'' 未知）。

    注：`gh run list --workflow` 不认 workflow 的 display name（报 could not find any
    workflows named …），故按提交过滤后再按 name 挑。
    """
    if not sha:
        return ''
    rc, out, _ = _gh(['run', 'list', '--repo', repo, '--commit', sha,
                      '--limit', '10', '--json', 'name,conclusion'])
    if rc != 0:
        return ''
    try:
        rows = json.loads(out or '[]')
    except ValueError:
        return ''
    for row in rows:
        if row.get('name') == PAGES_WORKFLOW:
            return row.get('conclusion') or ''
    return ''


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


def _fmt_local(ts, fmt='%Y-%m-%d %H:%M'):
    return datetime.fromtimestamp(ts).strftime(fmt)


def _run_time(created_at):
    """run 创建时间 → 标题栏标识 `MM-DD HH:MM`（本机时区）。"""
    try:
        return datetime.fromisoformat(str(created_at).replace('Z', '+00:00')).astimezone().strftime('%m-%d %H:%M')
    except (ValueError, TypeError):
        return datetime.now().strftime('%m-%d %H:%M')


def parse_stats(log_text):
    """从 pytest 失败日志里取：失败数 / 通过数 / 涉及文件（只认 FAILED 行与 summary 行）。"""
    failed = passed = None
    files = []
    for ln in (log_text or '').splitlines():
        s = ln.strip()
        m = re.search(r'(\d+) failed,\s*(\d+) passed', s)
        if m:
            failed, passed = int(m.group(1)), int(m.group(2))
        m2 = re.search(r'\bFAILED (tests/[\w./-]+\.py)', s)
        if m2 and m2.group(1) not in files:
            files.append(m2.group(1))
    return {'failed': failed, 'passed': passed, 'files': files}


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


# ── 飞书三区消息渲染（§3.1–3.5 统一模板） ─────────────────────────────────

def _pages_impact(conclusion):
    if conclusion == 'success':
        return 'Pages 发布照常（已成功）'
    if conclusion == 'failure':
        return 'Pages 发布失败'
    return 'Pages 发布状态未知'


def _ref_line(rec, self_cmd):
    title = (rec.get('title') or '').strip().replace('\n', ' ')
    if len(title) > 60:
        title = title[:59] + '…'
    commit = f"提交 {rec.get('sha')}" + (f"（{title}）" if title else '')
    return (f"备注：run {rec.get('run_id')} · {commit}\n"
            f"  {self_cmd} · 明细 cache/records/ci-failures.jsonl")


def render_failure(rec, stats, pages, now_str):
    head = 'LLM Radar 测试失败'
    if stats.get('failed') is not None:
        head = f"LLM Radar 测试失败 {stats['failed']} 项"
        if stats.get('passed') is not None:
            head += f"（{stats['passed']} 通过）"
    files = stats.get('files') or []
    if files:
        head += '：' + (f"涉及 {files[0]}" if len(files) == 1
                        else f"涉及 {files[0]} 等 {len(files)} 个文件")
    return '\n'.join([
        f"**{TITLE_PREFIX}・{_run_time(rec.get('created'))}**",
        '---',
        '**结论**',
        f'- {head}',
        f'- 影响：测试闸门红；{_pages_impact(pages)}',
        '**需要你配合**',
        '- 无需动作；由评审后提交修复（本卡只报不改代码）',
        '---',
        f'来源：{SOURCE}',
        f'时间：{now_str}',
        _ref_line(rec, f"自查 `gh run view {rec.get('run_id')} --log-failed`"),
    ])


def render_exhausted(rec, pages, now_str):
    return '\n'.join([
        f"**{TITLE_PREFIX}・{_run_time(rec.get('created'))}**",
        '---',
        '**结论**',
        f'- runner 排队取消，自动重跑 {MAX_ATTEMPTS} 次后仍失败（无测试步失败）',
        f'- 影响：测试闸门红；{_pages_impact(pages)}',
        '**需要你配合**',
        '- 无需动作；等下一轮推送或手动重推',
        '---',
        f'来源：{SOURCE}',
        f'时间：{now_str}',
        _ref_line(rec, f"自查 `gh run view {rec.get('run_id')}`"),
    ])


def process(runs, state, *, now=None, dry_run=False, repo=DEFAULT_REPO,
            state_path=None, failures_path=None):
    """处理一批 run → (events, state)。events 是给人看的整卡文本。"""
    now = time.time() if now is None else now
    state.setdefault('enabled_at', now)
    now_str = _fmt_local(now)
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
        rec['title'] = (r.get('displayTitle') or '').strip()
        rec.setdefault('created', r.get('createdAt'))
        jobs = run_jobs(rid, repo)
        kind = classify(r, jobs)
        rec['kind'] = kind

        if kind == 'infra_cancelled':
            if rec.get('attempts', 0) >= MAX_ATTEMPTS:
                if rec.get('notified'):
                    continue
                rec['notified'] = True
                pages = '' if dry_run else pages_conclusion(r.get('headSha') or '', repo)
                events.append(render_exhausted(rec, pages, now_str))
                continue
            waited = now - float(rec.get('last_attempt_at') or 0)
            if rec.get('attempts', 0) and waited < RETRY_GAP_S:
                continue
            if dry_run:
                continue
            ok, detail = rerun(rid, repo)
            rec['attempts'] = rec.get('attempts', 0) + 1
            rec['last_attempt_at'] = now
            if not ok:
                sys.stderr.write(f"⚠️ ci-watch: rerun {rid} 失败: {detail}\n")
            # 重跑本身静默（自愈动作不推飞书）；耗尽后才发卡
        elif kind == 'failed':
            if rec.get('notified'):
                continue
            rec['notified'] = True
            stats, pages = {}, ''
            if not dry_run:
                log = failed_log(rid, repo)
                stats = parse_stats(log)
                _record_failure(rec, log, failures_path)
                pages = pages_conclusion(r.get('headSha') or '', repo)
            events.append(render_failure(rec, stats, pages, now_str))
    return events, state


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
        print('\n\n'.join(events))
    return 0


if __name__ == '__main__':
    # 唯一捕获点 (§11.1-1)：文案/退出码同源 cli_interrupt (§11.2)，禁手抄第二份
    from cli_interrupt import emit  # 入口段内 import ⇒ 被 importlib 加载时零副作用

    try:
        sys.exit(main())
    except KeyboardInterrupt:
        emit('python3 scripts/ci-watch.py', sys.argv)
