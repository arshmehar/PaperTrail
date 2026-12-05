"""Phase 1: a tool-calling agent loop written by hand, with no framework.

The whole agent is one loop:
  1. REASON:  send the conversation to the model. It either answers or asks for tools.
  2. ACT:     we run the tools it asked for.
  3. OBSERVE: we append the results to the conversation and go back to 1.
It stops when the model answers without asking for a tool, or when we hit max_steps.

Run:  python agent/raw_loop/agent.py "your question"
      python agent/raw_loop/agent.py --check    (tests tool-error handling, no LLM needed)
"""

import json
import sys

import ollama

import arxiv_client

MODEL = "qwen3:8b"

SYSTEM_PROMPT = """You are a research assistant that answers questions about ML papers using arXiv.
Rules:
- Use the tools to find information. Never answer from memory.
- Cite every paper you mention by its arXiv id.
- If a search returns papers that don't fit the question, search again with different words.
- If a tool returns an ERROR, read it and decide what to do next. Never invent the missing result.
- If the tools can't answer the question, say so."""


# ---- Tools: plain Python functions. They return strings because the model can only read text.

def search_papers(query: str, max_results: int = 5) -> str:
    # The model picks max_results, so cap it: 500 results would flood its context window
    return json.dumps(arxiv_client.search(query, min(int(max_results), 20)))


def get_paper_abstract(arxiv_id: str) -> str:
    return json.dumps(arxiv_client.get_abstract(arxiv_id))


TOOLS = {"search_papers": search_papers, "get_paper_abstract": get_paper_abstract}

# What the model actually sees: a name, a description and a JSON Schema for the arguments.
# It never sees the Python code above, so the description is all it has to decide WHEN to call a tool.
TOOL_SCHEMAS = [
    {"type": "function", "function": {
        "name": "search_papers",
        "description": "Search arXiv for papers by keywords. Returns a list of papers with arXiv id, "
                       "title, authors and publish date, but NOT the abstract.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Keywords, e.g. 'grouped query attention'"},
            "max_results": {"type": "integer", "description": "How many papers to return (default 5, max 20)"},
        }, "required": ["query"]},
    }},
    {"type": "function", "function": {
        "name": "get_paper_abstract",
        "description": "Get the title, authors, publish date and abstract of one arXiv paper by its id.",
        "parameters": {"type": "object", "properties": {
            "arxiv_id": {"type": "string", "description": "arXiv id, e.g. '2305.13245'"},
        }, "required": ["arxiv_id"]},
    }},
]


def run_tool(name: str, args: dict) -> str:
    """ACT: run one tool call. Every failure becomes an ERROR string the model can read, never a crash."""
    if name not in TOOLS:
        return f"ERROR: unknown tool {name!r}. Available tools: {list(TOOLS)}"
    try:
        return TOOLS[name](**args)
    except Exception as e:  # wrong argument names (TypeError), bad id (ValueError), no network (URLError)...
        return f"ERROR: {type(e).__name__}: {e}"


def run_agent(question: str, max_steps: int = 8, model: str = MODEL) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": question},
    ]
    tool_calls_made = 0

    for step in range(1, max_steps + 1):
        # REASON: the model has no memory between calls. Each call we resend the WHOLE conversation,
        # including every earlier tool result. This list is the agent's entire memory.
        # think=False skips qwen3's hidden reasoning pass, so each step is faster. Turn it on to compare.
        response = ollama.chat(model=model, messages=messages, tools=TOOL_SCHEMAS, think=False)
        msg = response.message
        # Keep the model's own tool requests in the history too. Without them, the tool results
        # that follow would look like they came from nowhere.
        messages.append(msg)

        if not msg.tool_calls:
            # Stop condition 1: the model answered instead of asking for another tool.
            if tool_calls_made == 0:
                print("WARNING: answered without calling any tool, so this came from the model's memory")
            return {"answer": msg.content, "steps": step, "stopped_because": "answered",
                    "tool_calls": tool_calls_made, "messages": messages}

        for call in msg.tool_calls:
            name, args = call.function.name, call.function.arguments  # Ollama already parses arguments into a dict
            print(f"[step {step}] {name}({dict(args)})")
            result = run_tool(name, args)  # ACT
            print(f"           -> {result[:150]}{'...' if len(result) > 150 else ''}")
            # OBSERVE: the result goes into the conversation, and the model reads it on the next call.
            messages.append({"role": "tool", "content": result, "tool_name": name})
            tool_calls_made += 1

    # Stop condition 2: the step budget ran out. Without it, a confused model could loop forever.
    return {"answer": None, "steps": max_steps, "stopped_because": "max_steps",
            "tool_calls": tool_calls_made, "messages": messages}


def _check():
    assert run_tool("nope", {}).startswith("ERROR: unknown tool")
    assert run_tool("get_paper_abstract", {"id": "2305.13245"}).startswith("ERROR: TypeError")
    assert run_tool("get_paper_abstract", {"arxiv_id": "0000.00000"}).startswith("ERROR: ValueError")
    assert "GQA" in run_tool("get_paper_abstract", {"arxiv_id": "2305.13245"})
    print("ok: every tool failure comes back as a message instead of a crash")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        _check()
    else:
        question = " ".join(sys.argv[1:]) or \
            "Find the paper that introduced grouped-query attention and summarize its abstract."
        result = run_agent(question)
        print(f"\nstopped: {result['stopped_because']} after {result['steps']} steps, "
              f"{result['tool_calls']} tool calls\n")
        print(result["answer"])
