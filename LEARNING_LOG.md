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
