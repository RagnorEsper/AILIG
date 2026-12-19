"""Print one controlled repair request without its reference answer."""
import argparse
import json
import sys

from tools.context2b.measure import HERE, patch, vectors, observe, render, count, choose


def prompt(task, index):
    edits = json.loads((HERE/"changes.json").read_bytes())["tasks"][task]
    if not 0 <= index < len(edits):
        raise ValueError("invalid trial index")
    row = edits[index]
    path = HERE/(task+".ailig")
    original = patch.build_snapshot(path.read_text(),path.name)
    key = row["node"]
    edit = patch.build_patch(original,{key:row["mutation"]})
    changed = patch.apply(original,edit,[key])["snapshot"]
    if changed["snapshot_sha256"] != row["edited_sha256"]:
        raise ValueError("input drift")
    linked = patch._replay(changed)
    case = vectors()[task][row["witness"]]
    prompts, _, _ = render(changed,key,case,observe(linked,case),linked)
    choices = dict(zip(("source","slice"),prompts[:2],strict=True))
    sizes = dict(zip(choices,count(list(choices.values())),strict=True))
    return choices[choose(sizes)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("task",choices=["expr","vm","store","rle"])
    parser.add_argument("index",type=int,choices=range(25))
    args = parser.parse_args()
    sys.stdout.buffer.write(prompt(args.task,args.index).encode())
