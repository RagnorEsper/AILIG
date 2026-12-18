"""Compare raw bytes and exit codes with standalone programs on Linux."""
from pathlib import Path
import subprocess

from tools.novel.evaluate import require


def check(tmp, rows, malformed):
    here = Path(__file__).resolve().parent
    for cmd in (["cc", "-O2", "-Wall", "-Wextra", "-Werror", here/"control.c"],
                ["rustc", "--edition", "2024", "-D", "warnings", "-O", here/"control.rs"]):
        exe = tmp/cmd[0]
        subprocess.run([*cmd, "-o", exe], check=True, timeout=90)
        for raw, encoded in rows:
            for args, data, target in [([], raw, encoded), ([str(len(raw))], encoded, raw)]:
                result = subprocess.check_output([exe,*args], input=data, timeout=5)
                require(result == target, "control output mismatch")
        for data, limit, reason in malformed:
            result = subprocess.run([exe,str(limit)], input=data, capture_output=True, timeout=5)
            require(result.returncode == (3 if reason == "truncated stream" else 2),
                    "control accepted invalid data or reported wrong error")
