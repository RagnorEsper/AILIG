from dataclasses import replace
import unittest

from tools.chain.replay import BASE, edit, source, verify_history


class ChainTests(unittest.TestCase):
    def test_order_and_reversal(self):
        verify_history()
        state = BASE
        edits = []
        for i in range(1, 101):
            change = edit(state, source(i))
            state = change.apply(state)
            with self.assertRaises(ValueError):
                change.apply(state)
            edits.append(change)
        for change in reversed(edits):
            state = change.apply(state, undo=True)
        self.assertEqual(state, BASE)

    def test_corruption(self):
        change = edit(BASE, source(1))
        for fault in (replace(change, index=0), replace(change, inserted=()),
                      replace(change, child="0"*64)):
            with self.assertRaises(ValueError):
                fault.apply(BASE)
        with self.assertRaises(ValueError):
            change.apply(BASE, undo=True)
        with self.assertRaises(ValueError):
            edit(BASE, BASE)
