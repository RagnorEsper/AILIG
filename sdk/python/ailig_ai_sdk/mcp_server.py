"""Experimental local stdio MCP server. No execution or mutation tools."""
import os
import threading

import anyio
from mcp.server.fastmcp import FastMCP
from .client import BackendError, Client
from .execution import Budget, Executor


def main():
    executable = os.environ.get("AILIG_SDK_BIN")
    if not executable:
        raise SystemExit("Set AILIG_SDK_BIN to the trusted ailig-ai-sdk executable")
    client = Client(executable)
    server = FastMCP("AILIG experimental read-only")

    @server.tool()
    def ailig_capabilities() -> dict:
        """Discover supported local AILIG SDK operations and limits."""
        return client.capabilities()

    @server.tool()
    def ailig_check(source: str) -> dict:
        """Compile and validate minimal AILIG-G source without executing it."""
        try:
            return client.check(source)
        except (ValueError, BackendError) as exc:
            raise ValueError(str(exc)) from exc

    if os.environ.get("AILIG_ENABLE_EXECUTION") == "1":
        runner = os.environ.get("AILIG_RUNNER_BIN")
        if not runner:
            raise SystemExit("Set AILIG_RUNNER_BIN when execution is enabled")
        executor = Executor(runner, authorized=True)

        @server.tool()
        async def ailig_execute(source: str) -> dict:
            """Execute a pure AILIG-G program under operator-enabled default quotas."""
            cancel = threading.Event()
            try:
                return await anyio.to_thread.run_sync(
                    lambda: executor.execute(source, Budget(), cancel), abandon_on_cancel=True)
            finally:
                cancel.set()

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
