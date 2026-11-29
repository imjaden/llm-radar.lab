"""Test merge_entities: normal merge, missing id, name dedup, edge cases."""
import pytest

class TestMergeEntities:
    def test_normal_merge(self, temp_snapshot):
        new = {"providers": [{"id": "anthropic", "name": "Anthropic",
                              "country": "美国", "hot_score": 90,
                              "confidence": "high"}]}
        result = temp_snapshot.merge_entities(new)
        assert result is not None
        providers = result["providers"]
        new_providers = [p for p in providers if p["id"] == "anthropic"]
        assert len(new_providers) > 0

    def test_merge_existing_id(self, temp_snapshot):
        import datetime
        today = datetime.date.today().isoformat()
        new = {"providers": [{"id": "openai", "name": "OpenAI",
                              "country": "美国", "hot_score": 99,
                              "last_event_date": today,
                              "confidence": "high"}]}
        result = temp_snapshot.merge_entities(new)
        providers = result["providers"]
        updated = [p for p in providers if p["id"] == "openai"]
        assert updated[0]["hot_score"] == 99
        assert result["stats"]["updated_this_period"] >= 1

    def test_merge_no_id(self, temp_snapshot):
        new = {"providers": [{"name": "NoID", "country": "中国",
                              "hot_score": 50, "confidence": "medium"}]}
        result = temp_snapshot.merge_entities(new)
        assert result is not None

    def test_merge_empty(self, temp_snapshot):
        assert temp_snapshot.merge_entities({}) is None
        assert temp_snapshot.merge_entities(None) is None

    def test_merge_name_dedup(self, temp_snapshot):
        new = {"providers": [{"id": "openai-2", "name": "OpenAI",
                              "country": "美国", "hot_score": 92,
                              "confidence": "high"}]}
        result = temp_snapshot.merge_entities(new)
        count = sum(1 for p in result["providers"] if p["name"] == "OpenAI")
        assert count == 1

    def test_merge_all_dimensions(self, temp_snapshot):
        new = {
            "providers": [{"id": "tp", "name": "TP", "confidence": "high"}],
            "people": [{"id": "tpe", "name": "TPe", "confidence": "high"}],
            "tools": [{"id": "tt", "name": "TT", "confidence": "high"}],
            "llms": [{"id": "tl", "name": "TL", "confidence": "high"}],
            "hotspots": [{"id": "th", "title": "TH", "date": "2026-06-28",
                          "summary": "t", "confidence": "high"}],
        }
        result = temp_snapshot.merge_entities(new)
        for dim in ["providers", "people", "tools", "llms", "hotspots"]:
            assert result["stats"][f"total_{dim}"] >= 1

    def test_changelog_on_new(self, temp_snapshot):
        new = {"providers": [{"id": "cl-test", "name": "CLTest",
                              "confidence": "high"}]}
        result = temp_snapshot.merge_entities(new)
        assert any(e["type"] == "new" for e in result.get("changelog", []))



# ===== CL018：合并层（身份不变 / 新旧取舍 / 引用重映射 / 计数口径）=====

def _isolate(monkeypatch, collector):
    """Δ-2：合并层会写仓库根的 timestamp/overview 并归档 ⇒ 全部置空，避免脏工作树。"""
    for name in ('_write_timestamp', '_write_overview', '_archive_snapshot', '_auto_push'):
        monkeypatch.setattr(collector, name, lambda *a, **k: None)


def _seed(collector, snapshot):
    import json
    collector.snapshot_path.write_text(json.dumps(snapshot, ensure_ascii=False), encoding='utf-8')


class TestCL018MergeLayer:
    def test_entry_key_hit_identity_and_stats_consistency(self, temp_snapshot, monkeypatch):
        """T8：不同 id 同键命中 ⇒ 主 id 不变、事件字段不回退、changelog/stats 一致"""
        import datetime
        _isolate(monkeypatch, temp_snapshot)
        today = datetime.date.today().isoformat()
        old_date = (datetime.date.today() - datetime.timedelta(days=6)).isoformat()
        _seed(temp_snapshot, {
            'llms': [{'id': 'hunyuan-hy4-flash', 'name': '混元Hy4 flash', 'hot_score': 42,
                      'last_event_date': today, 'last_event': '旧事件'}],
            'changelog': [], 'stats': {},
        })
        out = temp_snapshot.merge_entities({'llms': [{'id': 'hy4-flash', 'name': '混元 Hy4 flash',
                                                      'hot_score': 10, 'last_event_date': old_date,
                                                      'last_event': '旧入站'}]})
        llms = out['llms']
        assert len(llms) == 1
        ent = llms[0]
        assert ent['id'] == 'hunyuan-hy4-flash', '合并不改身份（RIG-1）'
        assert ent['hot_score'] == 42, '入站更旧 ⇒ 热度不回退（RIG-2）'
        assert ent['last_event_date'] == today
        assert ent['last_event'] == '旧事件'
        updates = [c for c in out['changelog'] if c['type'] == 'update' and c['dimension'] == 'llms']
        assert len(updates) == 1 and updates[0]['id'] == ent['id']
        assert out['stats']['updated_this_period'] == 1
        assert out['stats']['total_llms'] == len(llms)

    def test_reference_remap_five_dims_and_isolation(self, temp_snapshot, monkeypatch):
        """T9：related_* 跟着改写；维度隔离（tools 的别名不改写 llms 引用）"""
        _isolate(monkeypatch, temp_snapshot)
        _seed(temp_snapshot, {
            'llms': [{'id': 'hunyuan-hy4-flash', 'name': '混元Hy4 flash', 'hot_score': 40,
                      'related_people': ['hy4-flash']},
                     {'id': 'other-llm', 'name': 'Other', 'related_people': ['p1']}],
            'people': [{'id': 'p1', 'name': 'P1'}],
            'tools': [{'id': 'tool-a', 'name': 'Tool A', 'related_llms': ['hy4-flash', 'other-llm']}],
            'hotspots': [{'id': 'hs1', 'title': 'H1', 'related_llms': ['hy4-flash', 'hy4-flash']}],
            'changelog': [], 'stats': {},
        })
        before_refs = 1 + 2 + 2
        out = temp_snapshot.merge_entities({'llms': [{'id': 'hy4-flash', 'name': '混元 Hy4 flash',
                                                      'hot_score': 41}]})
        llms = {e['id']: e for e in out['llms']}
        assert set(llms) == {'hunyuan-hy4-flash', 'other-llm'}
        tools = {e['id']: e for e in out['tools']}
        assert tools['tool-a']['related_llms'] == ['hunyuan-hy4-flash', 'other-llm'], '引用必须回填主 id'
        assert tools['tool-a']['related_llms'].count('hunyuan-hy4-flash') == 1, '保序去重'
        hs = out['hotspots'][0]
        assert hs['related_llms'] == ['hunyuan-hy4-flash'], '重复引用去重后只留一个'
        after_refs = len(tools['tool-a']['related_llms']) + len(hs['related_llms']) + 1
        assert after_refs == before_refs - 1, '一对一替换 + 去重：减 1 只来自重复项'

    def test_batch_same_key_two_arrivals(self, temp_snapshot, monkeypatch):
        """T10：同批两条同键到货 ⇒ 1 条；stats 按 (dim,id) 去重只计 1"""
        _isolate(monkeypatch, temp_snapshot)
        _seed(temp_snapshot, {'llms': [{'id': 'hunyuan-hy4-flash', 'name': '混元Hy4 flash',
                                        'hot_score': 40}], 'changelog': [], 'stats': {}})
        out = temp_snapshot.merge_entities({'llms': [
            {'id': 'hy4-flash', 'name': '混元 Hy4 flash', 'hot_score': 41},
            {'id': 'hunyuan-hy4-flash', 'name': '混元Hy4 flash', 'hot_score': 42},
        ]})
        assert len(out['llms']) == 1 and out['llms'][0]['id'] == 'hunyuan-hy4-flash'
        assert out['stats']['updated_this_period'] == 1

    def test_stale_inbound_not_regress_fields(self, temp_snapshot, monkeypatch):
        """T11：入站更新 ⇒ 覆盖；入站更旧 ⇒ 热度/日期/事件均不回退（双向往返）"""
        import datetime
        _isolate(monkeypatch, temp_snapshot)
        today = datetime.date.today().isoformat()
        old_date = (datetime.date.today() - datetime.timedelta(days=6)).isoformat()
        _seed(temp_snapshot, {'llms': [{'id': 'hunyuan-hy4-flash', 'name': '混元Hy4 flash',
                                        'hot_score': 42, 'last_event_date': old_date,
                                        'last_event': '旧'}], 'changelog': [], 'stats': {}})
        out = temp_snapshot.merge_entities({'llms': [{'id': 'hy4-flash', 'name': '混元 Hy4 flash',
                                                      'hot_score': 51, 'last_event_date': today,
                                                      'last_event': '新事件'}]})
        ent = out['llms'][0]
        assert (ent['hot_score'], ent['last_event_date'], ent['last_event']) == (51, today, '新事件')
        # 反向：入站更旧 ⇒ 全部保持
        out2 = temp_snapshot.merge_entities({'llms': [{'id': 'hy4-flash', 'name': '混元 Hy4 flash',
                                                       'hot_score': 5, 'last_event_date': old_date,
                                                       'last_event': '更旧事件'}]})
        ent2 = out2['llms'][0]
        assert ent2['id'] == 'hunyuan-hy4-flash'
        assert ent2['hot_score'] > 45, '入站更旧不得回退热度'
        assert ent2['last_event_date'] == today
        assert ent2['last_event'] == '新事件'


    def test_mixed_field_inbound_cannot_bypass_stale_gate(self, temp_snapshot, monkeypatch):
        """T11b（DR-1）：入站用一个更新的 recent_activity_date 抬起全局 max，
        仍不得把更旧的 last_event*/hot_score 写回；而 recent_activity 组应按新值进入。"""
        import datetime
        _isolate(monkeypatch, temp_snapshot)
        today = datetime.date.today()
        d6 = (today - datetime.timedelta(days=6)).isoformat()
        d10 = (today - datetime.timedelta(days=10)).isoformat()
        _seed(temp_snapshot, {'llms': [{'id': 'hunyuan-hy4-flash', 'name': '混元Hy4 flash',
                                        'hot_score': 42, 'hot_level': '温热',
                                        'last_event_date': d6, 'last_event': '旧事件A'}],
                              'changelog': [], 'stats': {}})
        out = temp_snapshot.merge_entities({'llms': [{'id': 'hy4-flash', 'name': '混元 Hy4 flash',
                                                      'hot_score': 10, 'last_event_date': d10,
                                                      'last_event': '更旧事件B',
                                                      'recent_activity_date': today.isoformat(),
                                                      'recent_activity': '今日动态'}]})
        ent = out['llms'][0]
        assert ent['id'] == 'hunyuan-hy4-flash'
        # 42 会随后被 _apply_time_decay 衰减（约 36），但绝不该落成入站值 10
        assert ent['hot_score'] > 20, f'热度被更旧入站拉低: {ent["hot_score"]}'
        assert ent['last_event_date'] == d6
        assert ent['last_event'] == '旧事件A'
        # 该组自带更新的锚 ⇒ 正常覆盖
        assert ent['recent_activity_date'] == today.isoformat()
        assert ent['recent_activity'] == '今日动态'
