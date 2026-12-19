import json
import unittest

from ailig import cfg_model_eval_0_5 as evaluation


class ModelEvaluation(unittest.TestCase):
    def test_disjoint_and_reproducible(self):
        train = {s for texts in evaluation.TRAIN.values() for s in texts}
        test = {s for s, _ in evaluation.TEST}
        self.assertEqual(len(test), len(evaluation.TEST))
        self.assertTrue(train.isdisjoint(test))
        model = evaluation.train()
        self.assertEqual(model, evaluation.train())
        result = evaluation.evaluate(model)
        self.assertEqual(result, json.loads(evaluation.EVIDENCE.read_text(encoding="utf-8")))
        self.assertEqual(result["totals"]["errors"], 5)
        self.assertEqual(result["totals"]["passed"], 14)
        self.assertEqual(result["totals"]["accepted"], 8)
        self.assertEqual(result["totals"]["accepted_failures"], 0)

    def test_lossless_bpe(self):
        merges = evaluation.train()["tokenizer"]["merges"]
        vocabulary = [bytes([i]) for i in range(256)]
        for left, right in merges:
            vocabulary.append(vocabulary[left] + vocabulary[right])
        for prompt, _ in evaluation.TEST:
            tokens = evaluation.encode(prompt, merges)
            self.assertEqual(b"".join(vocabulary[t] for t in tokens), prompt.encode())

    def test_predictions_are_not_labels(self):
        model = evaluation.train()
        result = evaluation.evaluate(model)
        for row in result["rows"]:
            tokens = evaluation.encode(row["prompt"], model["tokenizer"]["merges"])
            self.assertEqual(row["prediction"], evaluation.predict(tokens, model["weights"]))
            self.assertEqual(row["input_tokens"], len(tokens))
            self.assertEqual(row["attempts"], int(row["prediction"] != "skip"))
