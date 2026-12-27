"""Local CPU-time comparison of two reader builds, not an end-to-end C compiler comparison."""
import argparse
import hashlib
from pathlib import Path
import resource
import statistics
import subprocess


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def compare(readers, modes, repeats):
    for mode, path in modes:
        data = path.read_bytes()
        reference = None
        times = [[], []]
        for index in range(repeats):
            # Alternate ordering to reduce warm-up bias; each sample is a new process.
            for i in (range(2) if index % 2 == 0 else (1, 0)):
                start = cpu()
                run = subprocess.run([str(readers[i]), mode], input=data,
                                     capture_output=True, timeout=180, check=True)
                elapsed = cpu() - start
                result = (run.stdout, run.stderr)
                if reference is None:
                    reference = result
                if result != reference:
                    raise ValueError(f"{mode}: readers differ")
                times[i].append(elapsed)
        median = [statistics.median(t) for t in times]
        print(f"{mode} {len(data)} bytes: reference={median[0]:.6f}s "
              f"candidate={median[1]:.6f}s ratio={median[1]/median[0]:.3f} "
              f"samples={times} output={hashlib.sha256(reference[0]).hexdigest()}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reference", type=Path)
    p.add_argument("candidate", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("cir", type=Path)
    p.add_argument("--repeats", type=int, default=3)
    a = p.parse_args()
    if a.repeats < 3:
        p.error("at least three samples")
    compare((a.reference.resolve(), a.candidate.resolve()),
            (("--validate", a.source), ("--check-cir", a.cir), ("--asm-cir", a.cir)), a.repeats)


if __name__ == "__main__":
    main()
