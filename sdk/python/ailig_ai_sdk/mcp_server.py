"""Experimental local stdio MCP server. No execution or mutation tools."""
import os

from mcp.server.fastmcp import FastMCP
from .client import BackendError, Client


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

    server.run(transport="stdio")


if __name__ == "__main__":
    main()
