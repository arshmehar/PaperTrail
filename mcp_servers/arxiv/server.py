"""arXiv MCP server: exposes PaperTrail's arXiv tools to any MCP client (Inspector, Claude Desktop, LangGraph).

Phase 1 wired the tools into one agent by hand (schemas, dispatch, error strings). Here the SDK does that:
the function signature becomes the input schema, the docstring becomes the description the model reads,
and ToolError becomes a proper error result. arxiv_client.py still does the real work (HTTP, cache, rate limit).

Run:    .venv/bin/mcp dev mcp_servers/arxiv/server.py      (Inspector in the browser)
Check:  .venv/bin/python mcp_servers/arxiv/server.py --check
Never print() in this file: in stdio mode stdout IS the protocol channel, so a stray print corrupts it.
"""

import sys
import xml.etree.ElementTree as ET
from typing import Annotated, Any

from mcp.server import MCPServer  # MCP SDK v2: FastMCP no longer exists
from mcp.server.mcpserver.exceptions import ToolError  # its message reaches the model; other exceptions don't
from pydantic import Field

import arxiv_client  # same folder; both `mcp dev` and `python server.py` put it on the import path

mcp = MCPServer("arxiv")

# Errors the model didn't cause: tell it to retry or stop, not to change its input.
# OSError covers no network, timeouts and HTTP errors (urllib raises subclasses of it).
UPSTREAM_ERRORS = (OSError, ET.ParseError)


# Plain `def`, not `async def`: the client makes blocking HTTP calls. The SDK runs sync tools on worker
# threads, and arxiv_client's lock keeps parallel calls inside arXiv's 3-second limit.
@mcp.tool()
def search_papers(
    query: Annotated[str, Field(pattern=r"\S", description="Keywords, e.g. 'grouped query attention'. Every word must match.")],
    max_results: Annotated[int, Field(ge=1, le=20, description="How many papers to return.")] = 5,
    category: Annotated[
        str | None,
        Field(pattern=r"^[a-z-]+(\.[A-Za-z-]+)?$",
              description="Optional arXiv category to search inside, e.g. 'cs.CL' (language) or 'q-bio.GN' (genomics)."),
    ] = None,
) -> list[dict[str, Any]]:
    """Search arXiv for papers by keywords.

    Returns each paper's arXiv id, title, authors, publish date, categories and url, but NOT the abstract:
    call get_paper_metadata on an id before saying anything about what a paper contains.

    Results are ranked by keyword match, not importance. The paper that introduced a method is often
    missing, because follow-up papers repeat its name more. If an abstract credits earlier work
    (e.g. "proposed in (Ainslie et al., 2023)"), search the author's surname plus the method name.
    An empty list means nothing matched: try fewer or different words, or drop the category.
    """
    try:
        return arxiv_client.search(query, max_results, category)
    except UPSTREAM_ERRORS as e:
        raise ToolError(f"arXiv is unreachable or returned a bad response ({type(e).__name__}). "
                        "Try again in a moment; if it keeps failing, report that the search could not run.") from e


@mcp.tool()
def get_paper_metadata(
    arxiv_id: Annotated[str, Field(description="arXiv id, e.g. '2305.13245'. A version suffix like 'v2' is fine.")],
) -> dict[str, Any]:  # a bare `dict` gets no output schema in SDK v2, so no structured result
    """Get one arXiv paper's title, authors, publish date, categories, url and abstract.

    Use this to confirm what a paper is about before citing it; search results alone are not evidence.
    """
    try:
        return arxiv_client.get_abstract(arxiv_id)
    except ValueError as e:  # the model's input was wrong, so say how to fix it
        raise ToolError(f"{e}. Use an id from search_papers results, in the form '2305.13245'.") from e
    except UPSTREAM_ERRORS as e:
        raise ToolError(f"arXiv is unreachable or returned a bad response ({type(e).__name__}). "
                        "Try again in a moment.") from e


async def _check():
    """Start this file as a real stdio subprocess (like Claude Desktop does) and call every tool through MCP."""
    from mcp import Client, StdioServerParameters

    async with Client(StdioServerParameters(command=sys.executable, args=[__file__])) as client:
        tools = {t.name: t for t in (await client.list_tools()).tools}
        assert tools.keys() == {"search_papers", "get_paper_metadata"}, tools.keys()
        assert "NOT the abstract" in tools["search_papers"].description
        assert tools["search_papers"].input_schema["properties"]["max_results"]["maximum"] == 20

        r = await client.call_tool("search_papers", {"query": "Ainslie grouped query attention"})
        assert not r.is_error and "2305.13245" in str(r.structured_content), r

        r = await client.call_tool("search_papers", {"query": "attention", "max_results": 3, "category": "q-bio.GN"})
        assert not r.is_error and all("q-bio.GN" in p["categories"] for p in r.structured_content["result"]), r

        r = await client.call_tool("get_paper_metadata", {"arxiv_id": "2305.13245"})
        assert not r.is_error and "GQA" in r.structured_content["title"], r

        # Bad input is rejected with a readable error instead of crashing the server.
        for name, args, expect in [
            ("get_paper_metadata", {"arxiv_id": "0000.00000"}, "no arXiv paper"),
            ("search_papers", {"query": "attention", "max_results": 50}, "max_results"),
            ("search_papers", {"query": "   "}, "query"),
            ("search_papers", {"query": "attention", "category": "cs.CL OR all:x"}, "category"),
        ]:
            r = await client.call_tool(name, args)
            assert r.is_error and expect in r.content[0].text, (name, args, r.content)
    print("ok: 2 tools listed, 3 good calls answered, 4 bad calls returned errors")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        import asyncio
        asyncio.run(_check())
    else:
        mcp.run()  # stdio by default
