# Learning Log

One entry per work session, newest at the bottom.

<!-- Template
## YYYY-MM-DD: <short title>
- **Built:**
- **Key concepts:**
- **Decisions and why:**
- **Struggled with:**
-->

## 2026-12-05: Phase 0 setup + Phase 1 raw agent loop
- **Built:** Cloned the repo into `~/Desktop/agentic/PaperTrail`, created the folder layout, venv (Python 3.11), `requirements.txt` (`ollama==0.6.5`). `agent/raw_loop/arxiv_client.py` (search + abstract, disk cache, 3 s rate limit). `agent/raw_loop/agent.py`: hand-written tool-calling loop with two tools, `qwen3:8b` via Ollama. Claude wrote the loop at my request ("just do it") and walked me through it.
- **Key concepts:** An agent is a loop: reason (model call) → act (run the tool) → observe (append the result) → repeat. The model is stateless, so the `messages` list is the agent's entire memory. The model only sees tool *schemas*, never the code, so descriptions steer behavior. Tool errors are returned as text so the model can recover. Two stop conditions: no tool calls (answer) or `max_steps`.
- **What the first runs showed:**
  - GQA question: the agent summarized the wrong paper (QCQA, 2406.10247, a follow-up) and called it the paper that introduced GQA. That happened with thinking on and off. Junk results from search got trusted. This is the failure PaperTrail's verifier role exists to catch.
  - Bad id `9999.99999`: with `think=False` the model answered "doesn't exist" without calling a tool (from memory). With `think=True` it called the tool, got the ERROR, and reported it from evidence.
- **Decisions and why:** `ollama` SDK (free, local, bare tool-call format). Thin arXiv wrapper on the stdlib, so no extra dependencies. Tool schemas written by hand (practice for Phase 2 MCP). `max_results` capped at 20 so the model can't flood its own context.
- **Struggled with / open:** Phase 1 checkpoint questions not answered yet. Open: whether to default `think=True`, and how to make the agent notice that a paper is a follow-up rather than the original.
- **Design questions raised (to revisit in Phases 3, 5 and 7):**
  - When should the agent stop searching? Common topics, rare topics, and things never tried (can't prove a negative).
  - How to scope by context: long-context models only, bio/genomic models vs. language models. Maybe a `domain` field in Finding, and arXiv category filters.
  - Follow-up questions: same loop with kept history vs. a router that starts new research.

## 2026-12-06: Finishing Phase 1 (prompt tuning, thinking mode, chat mode)
- **Built:** A stronger system prompt (evidence rules, memory as a lead, how to spot follow-up papers, follow leads, at least 3 searches, only cite papers whose own abstract was fetched). A `search_papers` description that warns results are ranked by keyword match. `think=True` as the default. `--chat` mode: `run_agent(..., messages=...)` carries the conversation, so follow-ups work. The "from memory" warning now checks the whole history for tool results.
- **Key concepts:**
  - **Prompts steer, they don't enforce.** Four prompt versions never got qwen3:8b to find the original GQA paper (2305.13245). With thinking on, it improved from "cite the wrong paper" to "spot the follow-up and name Ainslie 2023 second-hand", but it never searched on that lead. The lead works when searched by hand: "Ainslie GQA" ranks it first.
  - **The weak stop condition.** In one run the model wrote "we need to look for..." as text instead of making the tool call. The loop treats any reply without tool calls as the final answer, so the agent stopped mid-thought.
  - **History is not memory.** In chat mode, "Who wrote it?" was answered with 0 tool calls, correctly, because the abstract was already in `messages`. Answering from the conversation is grounded; answering from training is not.
  - **Thinking mode:** 3-4x slower (about 25s vs 60-110s per question) but much more honest: it uses tools for the bad id and recognizes follow-up papers.
- **Decisions and why:** `think=True` as default, because correctness is the point of the project. Stopped prompt tuning after 4 rounds: what's missing is a check in code (e.g. "every cited id must have been fetched"), which is the verifier's job in Phase 4, not a prompt's.
- **Struggled with / open:** Phase 1 checkpoint questions still to answer. The GQA question is still unsolved on qwen3:8b. Candidates: a code-level citation check (Phase 4), a "you described a search but didn't call it" nudge in the loop, a bigger local model, Haiku for the final evals.

## 2026-12-28: Phase 2 starts: arXiv MCP server (search + metadata)
- **Built:** `mcp_servers/arxiv/server.py` with `search_papers` (keywords, `max_results` 1-20, optional arXiv category) and `get_paper_metadata` (title, authors, date, categories, abstract). It wraps the existing `arxiv_client.py`. `--check` starts the server as a real stdio subprocess, the way Claude Desktop does, and calls every tool through MCP: 3 good calls and 4 bad ones. Claude wrote it at my request ("just do it"), so the review question is reversed: I need to be able to explain every line.
- **Key concepts:**
  - **The SDK replaces Phase 1's hand wiring.** The function signature becomes the input schema, the docstring becomes the tool description, and `ToolError` becomes an error result (`isError`). Phase 1 needed hand-written schemas, a dispatch dict and `"ERROR: ..."` strings.
  - **Validation at the boundary.** `Field(ge=1, le=20)` and regex patterns reject bad arguments before my code runs, and the model gets a readable error back. This replaces Phase 1's `min(int(...), 20)` clamp.
  - **Two kinds of errors.** A bad id is the model's fault, so the message says how to fix it. arXiv being down is not, so the message says to retry or report it. Any exception other than `ToolError` reaches the model only as "Error executing tool", so it can't learn anything from it.
  - **stdout is the protocol.** In stdio mode one `print()` corrupts the JSON-RPC stream. Logs go to stderr.
  - **The return type is a schema too.** `list[dict[str, Any]]` and `dict[str, Any]` give an output schema and structured results. A bare `dict` gave neither (found by the self-check).
  - **The description carries Phase 1's lesson.** The `search_papers` docstring says the original paper is often missing and tells the model to search "author surname + method name" when an abstract credits earlier work.
- **Decisions and why:** Plain `def` tools, not `async def`, because the client blocks on HTTP; the SDK runs sync tools on threads and the client's lock keeps the 3 s limit. The category pattern also blocks query injection such as `"cs.CL OR all:x"`.
- **Next:** try it in the Inspector (`.venv/bin/mcp dev mcp_servers/arxiv/server.py`), then in Claude Desktop with the GQA question (does a stronger model follow the Ainslie lead?). Then the PDF utility, `get_paper_text` and `get_paper_section`.
