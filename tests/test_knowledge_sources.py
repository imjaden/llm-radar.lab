#!/usr/bin/env python3
"""模块真源 / 目录真源的 CI 断言（2026-12-13）。

为什么要在 pytest 里再钉一遍（上游 `hm check knowledge` 已经能查）：
  本仓 CI 只跑 pytest，`hm check` 靠人工。2026-12-12 修门禁时才发现
  `documents/ops/twitter-login-persistence-…:91` 的裸 `|` 早就把表格切坏了，
  而它只在有人手工跑门禁时才会红 —— 漂移不等人。这里用零依赖断言把同一批口径
  搬进 CI：真源缺文件、模块三元指空、目录里出现无人引用的孤儿条目、被索引到的
  文档表格不自洽，都要在提交时就红，而不是等下一次人工门禁。
"""
import json
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MODULES = ROOT / 'config' / 'feature-modules.yaml'
TAXONOMY = ROOT / 'web' / 'knowledge' / 'taxonomy.json'
FORMS = {'hm子命令', 'web页', 'cron', 'skill'}


def _modules():
    return yaml.safe_load(MODULES.read_text(encoding='utf-8'))['modules']


def _tax():
    return json.loads(TAXONOMY.read_text(encoding='utf-8'))['items']


def test_every_tax_entry_points_at_a_real_file():
    """目录条目是「可点开的文档」：source 必须存在且非空，否则就是空壳页。"""
    missing = []
    for it in _tax():
        src = ROOT / it['source']
        if not src.is_file() or src.stat().st_size == 0:
            missing.append(it['source'])
    assert not missing, f'目录真源指向不存在的文档: {missing}'


def test_every_module_resolves_to_one_tax_entry():
    """模块表的 kb 三元必须精确命中一条目录条目（多命中或零命中都算错）。"""
    items = _tax()
    keys = [(i['group'], i['section'], i['title']) for i in items]
    problems = []
    for m in _modules():
        kb = m.get('kb') or {}
        triple = (kb.get('group'), kb.get('section'), kb.get('item'))
        n = keys.count(triple)
        if n != 1:
            problems.append(f"{m['id']} → {triple} 命中 {n} 次")
    assert not problems, '模块 ↔ 目录不闭合: ' + '; '.join(problems)


def test_ids_titles_and_forms_are_sane():
    mods = _modules()
    ids = [m['id'] for m in mods]
    assert len(ids) == len(set(ids)), f'模块 id 重复: {ids}'
    bad_form = [f"{m['id']}={m.get('form')}" for m in mods if m.get('form') not in FORMS]
    assert not bad_form, f'形态不在枚举内: {bad_form}'
    missing_entry = [m['id'] for m in mods if not (m.get('entry') or '').strip()]
    assert not missing_entry, f'模块缺入口: {missing_entry}'

    titles = [i['title'] for i in _tax()]
    assert len(titles) == len(set(titles)), f'目录条目重名: {titles}'


# 总览组 = 仓库入口文档（README / AGENTS / features），不是「可敲可点的入口」，
# 按上游模式 A 口径「择要登记，不判红」不进模块表（2026-12-14 知识库升 A 时新增）。
OVERVIEW_GROUP = 'overview'


def test_no_orphan_tax_entry():
    """反向：目录里有、模块表里没人引用 ⇒ 上游门禁会一直 warn（永不消失的信号）。

    例外：总览组入口文档（OVERVIEW_GROUP）不占模块位 —— 模块表口径是
    「用户真正敲/点得到的入口」，README/AGENTS/features 是读的不是敲的。
    """
    referenced = {(m['kb']['group'], m['kb']['section'], m['kb']['item']) for m in _modules()}
    orphans = [f"{i['group']}/{i['section']}/{i['title']}" for i in _tax()
               if i['group'] != OVERVIEW_GROUP
               and (i['group'], i['section'], i['title']) not in referenced]
    assert not orphans, f'无人引用的目录条目: {orphans}'


def _cells(line):
    """按未转义的 `|` 切列；`\\|` 是单元格内的字面竖线（2026-12-12 那类错就出在这）。"""
    return len(re.split(r'(?<!\\)\|', line.strip()))


def _table_defects(path):
    """→ [(行号, 表头列数, 该行列数)]；跳过代码围栏与分隔行。"""
    out, in_fence, header = [], False, None
    for no, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        line = raw.strip()
        if line.startswith('```'):
            in_fence, header = not in_fence, None
            continue
        if in_fence:
            continue
        if not line.startswith('|'):
            header = None
            continue
        if header is None:
            header = _cells(line)
            continue
        if set(line) <= set('|:- '):
            continue
        n = _cells(line)
        if n != header:
            out.append((no, header, n))
    return out


def test_indexed_docs_have_consistent_tables():
    """被目录索引到的文档表格必须自洽（读者从索引点进去，第一眼就是这些表）。"""
    problems = []
    for it in _tax():
        for no, hdr, got in _table_defects(ROOT / it['source']):
            problems.append(f"{it['source']}:{no} 列数 {got} ≠ 表头 {hdr}")
    assert not problems, '表格列数不一致（单元格内裸 `|` 需写成 `\\|`）: ' + '; '.join(problems)
