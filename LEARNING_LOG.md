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
