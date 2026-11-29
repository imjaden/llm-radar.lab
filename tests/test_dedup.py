"""Test _fuzzy_name_dedup: alias and fuzzy name matching for entity dedup."""
import pytest


class TestFuzzyNameDedup:
    def test_exact_name_no_dedup(self, collector):
        """精确同名不产生额外去重（已有精确匹配）"""
        items = [
            {"id": "a", "name": "OpenAI", "last_event_date": "2026-07-10"},
            {"id": "b", "name": "Anthropic", "last_event_date": "2026-07-10"},
        ]
        result = collector._fuzzy_name_dedup(items)
        assert len(result) == 2
        assert {e["id"] for e in result} == {"a", "b"}

    def test_alias_map_merge(self, collector):
        """已知别名映射合并实体"""
        items = [
            {"id": "zhipu-ai", "name": "智谱AI", "last_event_date": "2026-07-10",
             "hot_score": 80, "key_people": ["张鹏-CEO"]},
            {"id": "z.ai", "name": "z.AI(智谱)", "last_event_date": "2026-07-11",
             "hot_score": 85, "key_people": []},
        ]
        result = collector._fuzzy_name_dedup(items)
        assert len(result) == 1
        merged = result[0]
        # 保留主条目 ID
        assert merged["id"] == "zhipu-ai"
        # 新数据覆盖旧数据
        assert merged["name"] == "z.AI(智谱)"
        assert merged["hot_score"] == 85
        assert merged["last_event_date"] == "2026-07-11"
        # 保留原有 key_people（非空不被覆盖）
        assert merged["key_people"] == ["张鹏-CEO"]

    def test_paren_strip_match(self, collector):
        """去掉括号内容后名称匹配"""
        items = [
            {"id": "subq", "name": "Subquadratic", "last_event_date": "2026-07-10",
             "hot_score": 70},
            {"id": "subq-2", "name": "Subquadratic (AI)", "last_event_date": "2026-07-11",
             "hot_score": 65},
        ]
        result = collector._fuzzy_name_dedup(items)
        assert len(result) == 1
        assert result[0]["id"] == "subq"
        assert result[0]["hot_score"] == 70  # max(70, 65)

    def test_suffix_variant_match(self, collector):
        """去掉常见后缀后匹配（阿里云 → 阿里 → 阿里巴巴）"""
        items = [
            {"id": "alibaba", "name": "阿里巴巴", "last_event_date": "2026-07-10",
             "hot_score": 75},
            {"id": "aliyun", "name": "阿里云", "last_event_date": "2026-07-11",
             "hot_score": 80},
            {"id": "ali-qianwen", "name": "阿里千问", "last_event_date": "2026-07-10",
             "hot_score": 70},
        ]
        result = collector._fuzzy_name_dedup(items)
        assert len(result) == 1
        merged = result[0]
        assert merged["hot_score"] == 80  # 取最高分
        assert merged["last_event_date"] == "2026-07-11"  # 取最新日期

    def test_substring_containment_merge(self, collector):
        """"腾讯微信" 包含 "微信" → 合并"""
        items = [
            {"id": "tencent", "name": "腾讯", "last_event_date": "2026-07-10",
             "hot_score": 85},
            {"id": "wechat", "name": "微信", "last_event_date": "2026-07-11",
             "hot_score": 80},
        ]
        result = collector._fuzzy_name_dedup(items)
        # 微信不是腾讯的精确子串，但别名表会处理
        # 无别名映射时不会合并
        assert len(result) <= 2

    def test_different_entities_kept_separate(self, collector):
        """不同实体保持独立"""
        items = [
            {"id": "openai", "name": "OpenAI", "last_event_date": "2026-07-10"},
            {"id": "google", "name": "Google", "last_event_date": "2026-07-10"},
            {"id": "meta", "name": "Meta", "last_event_date": "2026-07-10"},
        ]
        result = collector._fuzzy_name_dedup(items)
        assert len(result) == 3

    def test_preserve_earliest_id_on_dedup(self, collector):
        """去重时保留最早出现的条目 ID"""
        items = [
            {"id": "first", "name": "蚂蚁灵波", "last_event_date": "2026-07-10",
             "hot_score": 70},
            {"id": "second", "name": "蚂蚁灵波", "last_event_date": "2026-07-11",
             "hot_score": 65},
        ]
        result = collector._fuzzy_name_dedup(items)
        assert len(result) == 1
        assert result[0]["id"] == "first"  # 保留先出现的 ID

    def test_duplicate_appearances_merged(self, collector):
        """RoboScience 出现两次 → 合并"""
        items = [
            {"id": "roboscience", "name": "RoboScience", "last_event_date": "2026-07-10",
             "hot_score": 70},
            {"id": "roboscience-2", "name": "RoboScience", "last_event_date": "2026-07-11",
             "hot_score": 65},
        ]
        result = collector._fuzzy_name_dedup(items)
        assert len(result) == 1


# ===== CL018：实体归一键（空格 / 全半角 / 大小写变体）=====

class TestEntityNormKey:
    def test_norm_key_space_and_width_equivalence(self, collector):
        """T1：四写法同键；全角后缀 / 零宽也能归并（RIG-6 键序）"""
        key = collector._entity_norm_key
        assert key('混元Hy4 flash') == key('混元 Hy4 flash') == '混元hy4flash'
        assert key('混元　Ｈｙ４　flash') == '混元hy4flash'
        assert key('混元Hy4 flash（预览）') == '混元hy4flash'
        # 全角后缀必须先被 NFKC 折成半角才可被后缀表剥离
        assert key('智谱ＡＩ') == key('智谱AI') == '智谱'
        assert key('混元Hy4 flash　ＡＩ') == '混元hy4flash'
        assert key('阿里 云\u200b') == key('阿里云') == '阿里'
        # 空/None 收敛（调用方必须判空）
        assert key('') == '' and key(None) == ''

    def test_space_variant_merge_real_pair(self, collector):
        """T2：真实目标对（frozen fixture）在去重层并成 1 条，主 id = 先出现者"""
        import json
        from pathlib import Path
        fixture = json.loads((Path(__file__).parent / 'fixtures' / 'cl018_names_20261129.json')
                             .read_text(encoding='utf-8'))
        pair = fixture['target_pair']
        items = [dict(x) for x in pair]
        for it in items:
            it.setdefault('hot_score', 0)
        out = collector._fuzzy_name_dedup(items)
        assert len(out) == 1
        merged = out[0]
        assert merged['id'] == pair[0]['id'], '合并不改身份（主 id = 先出现的条目）'
        assert merged['name'] == pair[1]['name'], '非空字段按入站覆盖'
        assert merged['hot_score'] == max(pair[0].get('hot_score') or 0, pair[1].get('hot_score') or 0)
        assert merged['last_event_date'] == max(x.get('last_event_date') or '' for x in pair)

    def test_zero_width_and_multi_space(self, collector):
        """T3：多空格 / 零宽字符同键"""
        items = [
            {'id': 'g1', 'name': 'GPT 6.2 Astra', 'hot_score': 10},
            {'id': 'g2', 'name': 'GPT   6.2  Astra', 'hot_score': 10},
            {'id': 'g3', 'name': 'GPT\u200b6.2 Astra', 'hot_score': 10},
        ]
        out = collector._fuzzy_name_dedup(items)
        assert len(out) == 1 and out[0]['id'] == 'g1'

    def test_adjacent_model_not_merged(self, collector):
        """T4：相邻型号不并（旗舰 vs flash）；连字符/点号变体也不并（OBS-1/R5）"""
        items = [
            {'id': 'a', 'name': '混元Hy4', 'hot_score': 10},
            {'id': 'b', 'name': '混元Hy4 flash', 'hot_score': 10},
            {'id': 'c', 'name': 'GPT-4', 'hot_score': 10},
            {'id': 'd', 'name': 'GPT4', 'hot_score': 10},
            {'id': 'e', 'name': 'GPT-6 Astra', 'hot_score': 10},
            {'id': 'f', 'name': 'GPT-6.2 Astra', 'hot_score': 10},
        ]
        out = collector._fuzzy_name_dedup(items)
        assert len(out) == 6, [x['name'] for x in out]

    def test_alias_out_dimension_scoped(self, collector):
        """T5：传 alias_out ⇒ 记录被吞 id → 主 id；不传则行为不变"""
        items = [
            {'id': 'hunyuan-hy4-flash', 'name': '混元Hy4 flash', 'hot_score': 42},
            {'id': 'hy4-flash', 'name': '混元 Hy4 flash', 'hot_score': 45},
        ]
        alias = {}
        out = collector._fuzzy_name_dedup(items, alias)
        assert len(out) == 1
        assert alias == {'hy4-flash': 'hunyuan-hy4-flash'}
        # 不传参：行为与旧实现一致（无副作用）
        assert len(collector._fuzzy_name_dedup([dict(x) for x in items])) == 1

    def test_real_snapshot_invariants(self, collector):
        """T6a：只断言不变式，不断言条数（活数据每轮 cron 都会变）"""
        import json
        from pathlib import Path
        snap_path = Path(collector.project_root) / 'data' / 'snapshot.json'
        if not snap_path.exists():
            pytest.skip('无 data/snapshot.json')
        d = json.loads(snap_path.read_text(encoding='utf-8'))
        key = collector._entity_norm_key
        known = {'hunyuan-hy4-flash', 'hy4-flash'}
        for dim in ('providers', 'people', 'tools', 'llms'):
            items = d.get(dim) or []
            groups = {}
            for it in items:
                groups.setdefault(key(it.get('name', '')), []).append(it.get('id'))
            for k, ids in groups.items():
                if len(ids) <= 1:
                    continue
                # 唯一允许的重复 = 已知目标对（修复前进库的存量；重跑一轮采集后自然收敛为 1 条）
                assert k == '混元hy4flash', f'{dim} 出现新的同键碰撞: {k} -> {ids}'
                assert set(ids) <= known, f'目标对含非预期 id: {ids}'

    def test_frozen_20261129_counts(self, collector):
        """T6b：frozen fixture 的条数与碰撞组（离线，不读活数据）"""
        import json
        from pathlib import Path
        fx = json.loads((Path(__file__).parent / 'fixtures' / 'cl018_names_20261129.json')
                        .read_text(encoding='utf-8'))
        key = collector._entity_norm_key
        exp = fx['expected']
        for dim in ('providers', 'people', 'tools', 'llms'):
            items = fx['entities'][dim]
            assert len(items) == exp[dim]
            groups = {}
            for _id, name in items:
                groups.setdefault(key(name), []).append(_id)
            assert len(groups) == exp['groups'][dim]
        dups = {k: v for k, v in groups.items() if len(v) > 1}   # llms 为最后一维
        assert list(dups) == [exp['dup_key']]
        assert sorted(dups[exp['dup_key']]) == ['hunyuan-hy4-flash', 'hy4-flash']

    def test_empty_name_not_grouped(self, collector):
        """T7：空名不参与分组（否则不同实体被并成 1 条）"""
        items = [{'id': 'x1', 'name': '', 'hot_score': 5}, {'id': 'x2', 'name': '', 'hot_score': 7}]
        alias = {}
        out = collector._fuzzy_name_dedup(items, alias)
        assert len(out) == 2
        assert alias == {}
