#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""C1（2026-12-06）—— 合并末尾的「引用归一」：显示名 → 现存实体 id。

判据：
  · 只改写「归一键唯一命中」的引用（`Claude` → `claude`、`Mira Murati` → `mira-murati`）；
  · 归一键歧义（两条不同实体同键）**不改写**，计 dangling；
  · 对不上的（已归档 / 纯噪声）**原样保留**，计 dangling —— 丢弃是有损决策，不在合并路径做；
  · 改写不改变引用条数（一对一替换），重复命中按首次出现去重。
"""
import importlib.util
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
COLLECTOR = PROJECT_ROOT / 'llm-radar-collector.py'


def _collector():
    spec = importlib.util.spec_from_file_location('lr_ref_norm', COLLECTOR)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.LLMRadarCollector.__new__(mod.LLMRadarCollector)


def _snap(llms=None, people=None, others=None):
    return {'providers': [], 'people': people or [], 'tools': [], 'llms': llms or [],
            'hotspots': others or []}


class TestNormalizeRelatedRefs:
    def test_display_name_is_rewritten_to_id(self):
        c = _collector()
        snap = _snap(
            llms=[{'id': 'claude', 'name': 'Claude'}],
            people=[{'id': 'dario-amodei', 'name': 'Dario Amodei', 'related_llms': ['Claude']}],
        )
        fixed, dangling = c._normalize_related_refs(snap)
        assert fixed == 1 and dangling == 0
        assert snap['people'][0]['related_llms'] == ['claude']

    def test_space_variant_and_case_are_rewritten(self):
        c = _collector()
        snap = _snap(
            people=[{'id': 'mira-murati', 'name': 'Mira Murati'}],
            llms=[{'id': 'inkling-2-small', 'name': 'Inkling', 'related_people': ['mira  murati']}],
        )
        fixed, _ = c._normalize_related_refs(snap)
        assert fixed == 1
        assert snap['llms'][0]['related_people'] == ['mira-murati']

    def test_ambiguous_key_is_left_alone(self):
        """两条实体同归一键（不同 id）⇒ 歧义，不得猜一个改写。"""
        c = _collector()
        snap = _snap(
            llms=[{'id': 'foo-bar', 'name': 'Foo Bar'}, {'id': 'foobar-alt', 'name': 'FooBar'}],
            people=[{'id': 'sam-altman', 'name': 'Sam', 'related_llms': ['Foo Bar']}],
        )
        fixed, dangling = c._normalize_related_refs(snap)
        assert fixed == 0 and dangling == 1
        assert snap['people'][0]['related_llms'] == ['Foo Bar']

    def test_unknown_ref_is_preserved_not_dropped(self):
        c = _collector()
        snap = _snap(
            llms=[{'id': 'claude', 'name': 'Claude'}],
            people=[{'id': 'p', 'name': 'P', 'related_llms': ['Microsoft-Decision-1', 'claude']}],
        )
        fixed, dangling = c._normalize_related_refs(snap)
        assert fixed == 0 and dangling == 1
        assert snap['people'][0]['related_llms'] == ['Microsoft-Decision-1', 'claude']

    def test_valid_ids_and_hotspot_refs_are_scanned(self):
        c = _collector()
        snap = _snap(
            llms=[{'id': 'claude', 'name': 'Claude'}],
            others=[{'id': 'h1', 'related_llms': ['Claude']}],
        )
        fixed, dangling = c._normalize_related_refs(snap)
        assert (fixed, dangling) == (1, 0)
        assert snap['hotspots'][0]['related_llms'] == ['claude']

    def test_duplicate_hits_collapse_to_one(self):
        c = _collector()
        snap = _snap(
            llms=[{'id': 'claude', 'name': 'Claude'}],
            people=[{'id': 'p', 'name': 'P', 'related_llms': ['Claude', 'claude']}],
        )
        fixed, _ = c._normalize_related_refs(snap)
        assert snap['people'][0]['related_llms'] == ['claude']
        assert fixed == 1
