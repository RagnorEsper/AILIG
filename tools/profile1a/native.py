"""Exercise native scalar kernels with the pilot's batch convention on Linux."""
import argparse
import platform
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

from ailig.canonical import canonical_bytes
from tools.bench import pilot
from tools.bench.verify import verify
from tools.m9.evidence import read
from tools.profile1a.run import measure
from tools.profile1a.verify import DATA

HERE = Path(__file__).parent.resolve()
AS = Path("/usr/bin/as")
ABI = pilot.ROOT / "docs/fixtures/ailig_m3_target_abi_0_1.json"
BOUNDARY = """ailig 0.4
module bench.boundary
profile freestanding
export fn main(input:u64,state:u64) -> u64
  block entry(input:u64,state:u64)
    let offset:u32 = u64.to-u32.checked input
    return state
end
"""


def compile_kernel(tmp, name, text, reject=None, *, traps=True, symbol="ailig_entry", object_only=False):
    src = tmp / (name + ".ailig")
    src.write_text(text)
    obj = tmp / (name + ".o")
    cmd = [sys.executable, "-B", "-E", "-S", "-m", "ailig.backends.x86_64_scalar_0_1",
           "--source", src, "--target-abi", ABI, "--assembler", AS,
           "--assembler-sha256", pilot.digest(AS), "--output", obj, "--entry-symbol", symbol]
    if traps:
        cmd.append("--terminal-traps")
    if reject:
        res = subprocess.run(cmd, cwd=tmp, capture_output=True, timeout=60)
        if not res.returncode or reject not in res.stderr or obj.exists():
            raise ValueError("expected native diagnostic missing")
        return
    subprocess.run(cmd, cwd=tmp, stdout=subprocess.PIPE, check=True, timeout=60)
    if object_only:
        return obj
    exe = tmp / name
    subprocess.run(["cc", "-O2", tmp / "driver.c", obj, "-o", exe], check=True)
    return exe


def collect(tmp):
    controls = read(DATA / "pilot-linux.json")
    verify(controls)
    if pilot.output("git", "rev-parse", "HEAD:ailig") != pilot.TREE:
        raise ValueError("reference drift")
    archive = tmp / "reference.tar"
    subprocess.run(["git", "archive", "--output", archive, pilot.REFERENCE, "ailig"], cwd=pilot.ROOT, check=True)
    shutil.unpack_archive(archive, tmp, filter="data")
    driver = (pilot.HERE / "programs.c").read_text()
    driver = driver[:driver.index("static uint64_t number")] + (
        "extern uint64_t ailig_entry(uint64_t, uint64_t);\n" +
        driver[driver.index("int main("):].replace("run(argv[1], word,", "ailig_entry(word,"))
    (tmp / "driver.c").write_text(driver)
    subprocess.run(["cc", "-O2", tmp / "ailig/packaging/measure_linux.c", "-o", tmp / "measure"], check=True)
    report = dict(tree=pilot.TREE, host=platform.platform(), assembler=pilot.digest(AS), compiler=pilot.output("cc", "--version").splitlines()[0],
                  patch=pilot.digest(HERE / "narrow.patch"), driver=pilot.digest(tmp / "driver.c"), tasks={})
    for task in ("expr", "rle", "vm", "store"):
        source = (pilot.HERE / (task + ".ailig")).read_text()
        text = source.replace("ailig 0.3", "ailig 0.4", 1).replace("profile pure", "profile freestanding", 1)
        if task == "store":
            compile_kernel(tmp, task, text, b"unsupported scalar operation: u64.to-u32.checked")
            subprocess.run(["git", "apply", HERE / "narrow.patch"], cwd=tmp, check=True)
        exe = compile_kernel(tmp, task, text)
        rows = report["tasks"][task] = dict(binary=pilot.digest(exe), size=exe.stat().st_size, results={})
        for n, data in controls["results"][task].items():
            samples = []
            for i, case in enumerate(data["cases"]):
                raw = bytes.fromhex(case["data_hex"])
                words = [str(int.from_bytes(raw[j:j+8], "little")) for j in range(0, len(raw), 8)]
                cmd = [exe, task, str(case["initial"]), *words]
                for rep in range(10 if i == data["sample_case"] else 1):
                    out, stats = measure(tmp / "measure", cmd, False)
                    pilot.check_output("native", out, case["expected"], None)
                    if rep:
                        samples.append(stats)
            rows["results"][n] = dict(cases=len(data["cases"]), **pilot.summarize(samples))
    exe = compile_kernel(tmp, "boundary", BOUNDARY)
    for value in (0, 2**32-1, 2**32, 2**64-1):
        proc = subprocess.run([exe, "boundary", "42", str(value)], cwd=tmp, capture_output=True, timeout=5)
        if (proc.returncode, proc.stdout) != ((0, b"42\n") if value < 2**32 else (-signal.SIGILL, b"")):
            raise ValueError(f"conversion mismatch at {value}")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        report = collect(Path(directory))
    if args.output:
        args.output.write_bytes(canonical_bytes(report) + b"\n")
    for name, task in report["tasks"].items():
        print(name, [task["results"][str(n)]["median_wall_ns"] for n in (1, 16, 128)])
