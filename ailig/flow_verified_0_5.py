"""Trusted operator adapter. Never expose authority construction to a guest."""
from pathlib import Path
import subprocess
import tempfile

from ailig import g_flow_0_5 as source, hosted_flow_0_4 as flow
from ailig.canonical import canonical_bytes


class UnconfirmedFlow(RuntimeError):
    """Dispatch started. Inspect private journal before any further action."""


def execute(text, bindings, authorities, *, journal, session, binary, approved_sha256,
            timeout_ms=5000, cancel=None):
    """Check the exact approved artifact twice, dispatch once, then replay offline."""
    if not Path(binary).is_absolute() or type(journal) is not flow.Journal:
        raise ValueError("absolute trusted binary and private journal required")
    program = source.compile(text, bindings)
    if flow.canonical_hash(program) != approved_sha256:
        raise PermissionError("operator approval does not match flow")
    with tempfile.TemporaryDirectory(prefix="ailig-verified-") as tmp:
        root = Path(tmp)
        src, imports, receipt = [root/name for name in ("source.flow","imports.json","receipt.json")]
        src.write_bytes(text.encode("ascii"))
        imports.write_bytes(canonical_bytes(program["imports"]))

        def compare(mode,expected,*extra):
            result = subprocess.run([binary,"flow-0.5",mode,src,imports,*extra],
                                    cwd=root,stdin=subprocess.DEVNULL,capture_output=True,
                                    timeout=30,check=True)
            if result.stdout.rstrip(b"\r\n") != canonical_bytes(expected):
                raise ValueError("different Flow result from Rust")

        compare("check",program)
        result = journal.execute(program,authorities,session,timeout_ms=timeout_ms,cancel=cancel)
        try:
            flow.replay(program,result)
            receipt.write_bytes(canonical_bytes(result))
            compare("replay",result,receipt)
        except (OSError,ValueError,subprocess.SubprocessError) as exc:
            raise UnconfirmedFlow("post-dispatch verification failed, inspect journal before retry") from exc
        return result
