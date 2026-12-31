"""Local subprocess client. The operator supplies the trusted executable."""
import json
import os
import subprocess

SCHEMA = "ailig.ai-sdk/0.1"
MAX_BYTES = 65536


class BackendError(RuntimeError):
    """The local validator could not be reached or returned an invalid response."""


class Client:
    def __init__(self, executable: str | os.PathLike, timeout: float = 10):
        self.executable = os.fspath(executable)
        self.timeout = timeout

    def _request(self, operation: str, **fields: str) -> dict:
        data = json.dumps({"schema": SCHEMA, "operation": operation, **fields},
                          ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(data) > MAX_BYTES:
            raise ValueError("request exceeds byte limit")
        try:
            result = subprocess.run([self.executable], input=data, capture_output=True,
                                    timeout=self.timeout, check=True, shell=False)
            response = json.loads(result.stdout)
        except (OSError, subprocess.SubprocessError, ValueError) as exc:
            raise BackendError("local validator failed") from exc
        if not isinstance(response, dict) or response.get("schema") != SCHEMA or response.get("status") not in {"success", "invalid"}:
            raise BackendError("invalid validator response")
        return response

    def capabilities(self) -> dict:
        return self._request("capabilities")

    def check(self, source: str) -> dict:
        if not isinstance(source, str):
            raise TypeError("source must be a string")
        return self._request("check", source=source)
