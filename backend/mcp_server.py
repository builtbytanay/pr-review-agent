"""Read-only domain tools; stdout belongs exclusively to the MCP stdio protocol."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mcp.server.fastmcp import FastMCP  # noqa: E402

from backend import domain  # noqa: E402

mcp = FastMCP(domain.CONFIG["title"])


def register(name, description):
    @mcp.tool(name=name, description=description)
    def execute(payload: dict) -> str:
        return json.dumps(domain.tool(name, payload), ensure_ascii=False, allow_nan=False)


for tool_name, description in domain.TOOLS.items():
    register(tool_name, description)

if __name__ == "__main__":
    mcp.run(transport="stdio")
