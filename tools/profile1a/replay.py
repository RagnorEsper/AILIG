"""Check the experimental CLI against the archived first answers and budget failures."""
import argparse
from pathlib import Path
from unittest.mock import patch

from ailig.memory_json_0_4 import equal
from tools.m9.evidence import read
from tools.novel import evaluate, stress


def replay(binary):
    with patch.object(evaluate, "BIN", binary.resolve()):
        evaluate.require(equal(evaluate.evaluate(), read(evaluate.DOCS / "evaluation.json")),
                         "candidate changed first-answer evidence")
        evaluate.require(equal(stress.run(), read(evaluate.DOCS / "stress.json")),
                         "candidate changed budget evidence")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    replay(parser.parse_args().binary)
