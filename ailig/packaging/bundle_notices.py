"""Include the AILIG license and target-specific Cargo notices in experimental ZIPs."""

from copy import copy
from hashlib import sha256
from pathlib import Path
import shutil
import stat
import subprocess
from tempfile import TemporaryDirectory
import zipfile

from ailig import toolchain_bundle_0_4 as bundle
from ailig.packaging.third_party import inventory, payload


def add_notices(source, output, extra):
    with TemporaryDirectory(dir=output.parent) as directory:
        staged = Path(directory) / "bundle.zip"
        with zipfile.ZipFile(source) as original, zipfile.ZipFile(staged, "w") as archive:
            manifest = bundle._verified(original)
            for item in manifest["files"]:
                name = item["path"]
                if name in extra:
                    raise ValueError(f"bundle member already exists: {name}")
                archive.writestr(copy(original.getinfo(name)), original.read(name))
            for name, data in sorted(extra.items()):
                bundle._path(name)
                info = zipfile.ZipInfo(name)
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
                manifest["files"].append({
                    "path": name, "sha256": sha256(data).hexdigest(),
                    "bytes": len(data), "mode": 0o644,
                })
            manifest["files"].sort(key=lambda item: item["path"])
            archive.writestr(copy(original.getinfo("manifest.json")), bundle._json(manifest))
        digest = sha256(staged.read_bytes()).hexdigest()
        bundle.verify(staged, digest)
        with staged.open("rb") as source_file, output.open("xb") as output_file:
            try:
                shutil.copyfileobj(source_file, output_file)
            except OSError:
                output_file.close()
                output.unlink()
                raise
    return {"path": str(output), "sha256": digest, "manifest": manifest}


def build_pair(repository, binaries, first, second, *, target, revision, oracle_binary):
    report, texts = inventory(repository, target)
    extra = payload(report, texts)
    sysroot = Path(subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip())
    docs = sysroot / "share/doc/rust"
    for path in [docs / "COPYRIGHT-library.html", *sorted((docs / "licenses").glob("*.txt"))]:
        extra["metadata/rust/" + path.relative_to(docs).as_posix()] = path.read_bytes()
    extra["LICENSE"] = (repository / "ailig/LICENSE").read_bytes()
    extra["NOTICE"] = (repository / "ailig/NOTICE").read_bytes()
    extra["AUTHORS.md"] = (repository / "ailig/AUTHORS.md").read_bytes()
    extra["THIRD_PARTY_NOTICES.md"] = (repository / "ailig/THIRD_PARTY_NOTICES.md").read_bytes()
    with TemporaryDirectory(dir=first.parent) as directory:
        for index, output in enumerate((first, second)):
            raw = Path(directory) / f"raw-{index}.zip"
            bundle.create_bundle(
                repository, binaries, raw, target=target, revision=revision,
                oracle_binary=oracle_binary,
            )
            with_notices = add_notices(raw, output, extra)
            if index == 0:
                package = with_notices
            elif package["sha256"] != with_notices["sha256"]:
                raise ValueError("bundle bytes are not reproducible")
    return package
