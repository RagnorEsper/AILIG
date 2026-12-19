import json
from unittest import TestCase

from tools.context2b import cache_trial as trial
from tools.context2b.collect_cache import response
from tools.context2b.rfc import NAMES, _passes, baseline, cached_view, damaged


class CacheTrial(TestCase):
    def test_incremental_edits_and_rollback(self):
        _passes.cache_clear()
        self.addCleanup(_passes.cache_clear)
        modules = baseline()
        original = cached_view(modules)
        self.assertEqual(_passes.cache_info().misses, 4)
        for i, name in enumerate(NAMES[:2]):
            modules[name] = damaged(0 if i == 0 else 2)[name]
            self.assertEqual(set(cached_view(modules)), set(original) | set(NAMES[:i+1]))
            self.assertEqual(_passes.cache_info().misses, 5+i)
        self.assertEqual(cached_view(baseline()), original)
        self.assertEqual(_passes.cache_info().misses, 6)

    def test_counts_and_prompt_drift(self):
        data = json.loads(trial.OUT.read_text())
        order = list(trial.schedule(data["seed"]))
        trial.check_counts(data, order)
        first = data["records"][0][0]
        first["hits"] += 1
        with self.assertRaisesRegex(ValueError, "cache drift"):
            trial.check_counts(data, order)
        first["hits"] -= 1
        first["prompt_sha256"] = "modified"
        with self.assertRaisesRegex(ValueError, "unequal paired"):
            trial.check_counts(data, order)

    def test_response(self):
        done = dict(type="turn.completed", usage={"input_tokens": 10})
        item = dict(type="item.completed", item=dict(type="agent_message", text=" MORE "))
        def encode():
            return json.dumps(item)+"\n"+json.dumps(done)
        self.assertEqual(response(encode()), ("MORE", done["usage"]))
        item["item"]["type"] = "command_execution"
        with self.assertRaises(ValueError):
            response(encode())
        with self.assertRaises(ValueError):
            response(json.dumps(item))
