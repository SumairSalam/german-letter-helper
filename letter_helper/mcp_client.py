"""Small synchronous wrapper: start the MCP server, call some tools, stop it."""

import asyncio
import sys
import threading

from mcp import Client, StdioServerParameters

from letter_helper.mcp_server import ROOT

SERVER = StdioServerParameters(command=sys.executable, args=["-m", "letter_helper.mcp_server"], cwd=ROOT)


async def _call(calls: list[tuple[str, dict]]) -> list[dict]:
    results = []
    async with Client(SERVER) as client:
        for name, arguments in calls:
            result = await client.call_tool(name, arguments)
            if result.is_error:
                raise RuntimeError(" ".join(getattr(c, "text", "") for c in result.content))
            results.append(result.structured_content)
    return results


def call_tools(*calls: tuple[str, dict]) -> list[dict]:
    # A separate thread gives us a clean event loop, also inside Streamlit.
    outcome: dict = {}

    def work():
        loop = asyncio.ProactorEventLoop if sys.platform == "win32" else None
        try:
            with asyncio.Runner(loop_factory=loop) as runner:
                outcome["ok"] = runner.run(_call(list(calls)))
        except BaseException as error:
            outcome["error"] = error

    thread = threading.Thread(target=work)
    thread.start()
    thread.join()
    if "error" in outcome:
        error = outcome["error"]
        while isinstance(error, BaseExceptionGroup):
            error = error.exceptions[0]
        raise error
    return outcome["ok"]
