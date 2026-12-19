"""Source-level hints for AILIG structured branch diagnostics."""
import argparse
from pathlib import Path
import re

from ailig import ai_typed_patch_0_4 as patch

REASON = "branch targets must be distinct"
FUNCTION = re.compile(r"(?:export\s+)?fn\s+(\w+)\s*\(")
BLOCK = re.compile(r"block\s+(\w+)\s*\(")
BRANCH = re.compile(r"branch\s+\w+\s+then\s+(\w+)\s*\([^()]*\)\s+else\s+(\w+)\s*\([^()]*\)")


def explain(source, diagnostic):
    if REASON not in diagnostic:
        return diagnostic
    function = block = None
    hints = []
    for line, raw in enumerate(source.splitlines(), 1):
        text = raw.strip()
        if match := FUNCTION.match(text):
            function, block = match[1], None
        elif match := BLOCK.match(text):
            block = match[1]
        elif text == "end":
            function = block = None
        elif function and block and (match := BRANCH.fullmatch(text)) and match[1] == match[2]:
            hints.append(f"line {line} ({function}/{block}): then and else both target {match[1]}.")
    if not hints:
        return diagnostic
    return "\n".join([diagnostic, *hints,
        "Different arguments do not make targets distinct. Give one arm a new block "
        "with matching parameters and jump from it to the original target, preserving argument order."])


def diagnose(source, enhanced=True):
    try:
        patch.build_snapshot(source)
    except ValueError as exc:
        return explain(source, str(exc)) if enhanced else str(exc)
    return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    error = diagnose(parser.parse_args().file.read_text(encoding="utf8"))
    if error:
        parser.exit(1, error+"\n")
