"""Exercise the server through a separate MCP client process connection."""
import os
from pathlib import Path
import sys
import unittest

import anyio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[2]
SOURCE = "ailig 0.1\nmodule tests.mcp\nprofile pure\nlet answer:i32 = 42\nreturn answer\n"


class MCPTests(unittest.TestCase):
    def test_opt_in_execution(self):
        async def run():
            suffix = ".exe" if os.name == "nt" else ""
            target = ROOT / "ailig/validator-rs/target/debug"
            params = StdioServerParameters(command=sys.executable,
                args=["-m", "ailig_ai_sdk.mcp_server"],
                env={**os.environ, "AILIG_ENABLE_EXECUTION": "1",
                     "AILIG_SDK_BIN": str(target / ("ailig-ai-sdk" + suffix)),
                     "AILIG_RUNNER_BIN": str(target / ("ailig-ai-runner" + suffix))})
            with anyio.fail_after(30):
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        await session.initialize()
                        tools = await session.list_tools()
                        self.assertIn("ailig_execute", {tool.name for tool in tools.tools})
                        result = await session.call_tool("ailig_execute", {"source": SOURCE})
                        import json
                        self.assertFalse(result.isError)
                        self.assertEqual(json.loads(result.content[0].text)["receipt"]["result"]["value"], 42)
        anyio.run(run)

    def test_stdio_discovery_and_calls(self):
        async def run():
            executable = os.environ.get("AILIG_SDK_BIN", str(ROOT / "ailig/validator-rs/target/debug" /
                                         ("ailig-ai-sdk.exe" if os.name == "nt" else "ailig-ai-sdk")))
            params = StdioServerParameters(command=sys.executable,
                args=["-m", "ailig_ai_sdk.mcp_server"],
                env={**os.environ, "AILIG_SDK_BIN": executable})
            with anyio.fail_after(30):
                async with stdio_client(params) as (read, write):
                    async with ClientSession(read, write) as session:
                        initialized = await session.initialize()
                        self.assertEqual(initialized.serverInfo.name, "AILIG experimental read-only")
                        tools = await session.list_tools()
                        self.assertEqual({tool.name for tool in tools.tools}, {"ailig_capabilities", "ailig_check"})
                        result = await session.call_tool("ailig_check", {"source": SOURCE})
                        self.assertFalse(result.isError)
                        import json
                        payload = json.loads(result.content[0].text)
                        self.assertEqual(payload["status"], "success")
                        self.assertEqual(len(payload["canonical_sha256"]), 64)
                        invalid = await session.call_tool("ailig_check", {"source": "bad"})
                        self.assertEqual(json.loads(invalid.content[0].text)["status"], "invalid")
                        unknown = await session.call_tool("ailig_execute", {})
                        self.assertTrue(unknown.isError)
        anyio.run(run)


if __name__ == "__main__":
    unittest.main()
