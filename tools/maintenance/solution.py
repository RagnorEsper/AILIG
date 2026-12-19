"""Correct the second migration while preserving the frozen first answer."""
from tools.maintenance.changes import advance as first_attempt, replace


def advance(stage, root, packages):
    updated, result = first_attempt(stage, root, packages)
    if stage == 2:
        updated = replace(updated, "call bank.index.main key full\n",
                          "call bank.index.main key full state\n", 2)
        index = replace(result["bank.index"], "let bits:u64 = u64.and mask full",
                        "let selected:u64 = u64.and mask full")
        result["bank.index"] = replace(index, "shifted bits", "shifted selected")
    return updated, result
