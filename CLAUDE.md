# PaperTrail: A Technique-Tracking Research Agent

## What this project is

PaperTrail is an agent that researches **one specific ML technique across many models** and builds a verified, structured, growing picture of what labs tried, what worked, and what didn't.

Example question: *"How are recent models handling attention?"*

The agent plans the research, reads **primary sources** (papers, tech reports, Hugging Face configs, and model code), extracts findings into a fixed schema, **verifies** paper claims against configs and code, and synthesizes a comparison: trends across labs, a lineage of ideas, abandoned approaches, and open disagreements. Everything is stored in a persistent knowledge base that grows across sessions.

### Why this is different from asking a chatbot

A chat with web search can summarize, but it:

1. **Forgets.** Each chat starts from scratch. This agent keeps a persistent knowledge base.
2. **Rarely verifies against implementations.** This agent cross-checks papers against `config.json` and `modeling_*.py`.
3. **Skims.** This agent digs into ablation tables and appendices for "what didn't work."
4. **Doesn't know my own experiments.** This agent stores my experiment log and connects it to published findings.
5. **Doesn't watch for new work.** This agent can check for new models and papers and report what changed.

Every design decision should strengthen at least one of these five differences. If a feature doesn't, it's probably scope creep.

## Primary goal: learning

This is a **learning project first**. I want to understand agentic AI, LangGraph, and MCP deeply enough to explain every design decision in an interview. A working system I don't understand is a failure, even if it runs.

### Learning goals

By the end, I should be able to:

1. Build a tool-calling agent loop from scratch with no framework, and explain what LangGraph abstracts away.
2. Build MCP servers with clean tool schemas, and explain how MCP clients and servers communicate.
3. Design a LangGraph system with planning, parallel fan-out (map-reduce), subgraphs, conditional loops, state, and checkpointing.
4. Design a multi-agent system with distinct roles (planner, retriever, extractor, verifier, synthesizer) and explain why each role exists.
5. Do reliable structured extraction from messy documents using typed schemas.
6. Build long-term memory: a knowledge base the agent reads from and writes to across sessions.
7. Evaluate an agent rigorously against hand-labeled ground truth and a simpler baseline.
8. (Stretch) Let an agent take real actions safely: running experiments in a sandbox with a budget cap and human approval.

## How to work with me (instructions for Claude Code)

Follow these rules throughout the project:

- **Explain before you build.** Before starting a new component, briefly explain what it is, why we need it, and how it fits the architecture. Keep it short and concrete.
- **I write the core logic; you scaffold the boilerplate.** You may generate boilerplate freely (project structure, configs, Dockerfiles, API client wrappers, PDF-parsing utilities, plotting, test fixtures). For parts marked **[I BUILD]**, do not write the full implementation. Give me the function signature, a description of what it should do, hints, and pitfalls. Then review what I write.
- **Review my code honestly.** Point out bugs, unclear design, and better approaches. Don't just say it looks good.
- **Ask, don't assume.** If a design choice has real tradeoffs, present two or three options with pros and cons and let me choose.
- **Check my understanding.** At the end of each phase, ask me two or three questions about what we built. If my answer is off, explain and let me try again.
- **Keep a learning log.** After each work session, add a short entry to `LEARNING_LOG.md`: what we built, key concepts, decisions and why, and anything I struggled with.
- **Small steps.** Build in small, runnable increments. Every step should end with something I can run and see working.
- **If I ask you to "just do it",** you can write the code, but add comments explaining the non-obvious parts and walk me through it afterward.
- **Don't trust your own memory of model details.** When we need facts about a specific model (architecture, head counts, window sizes), get them from the actual paper, config, or code, not from what you remember. This project exists because unverified summaries are unreliable.

## Starting research topic

**Attention mechanisms in recent models.** Variants to cover include MHA, MQA, GQA, MLA, sliding-window attention, local/global mixes, and linear or hybrid attention.

Starting model list (confirm exact versions and availability with me before building ground truth): Gemma 3, ModernBERT, Kimi K2, DeepSeek-V3, Llama 3, Mistral, Qwen, and one or two others with linear or hybrid attention.

The system must stay **topic-agnostic**: attention is the first topic, and positional encodings, normalization, or MoE routing should work later without code changes.

## Tech stack

| Layer | Tool |
|---|---|
| Language | Python 3.11+ |
| Agent orchestration | LangGraph |
| Tool servers | MCP (official Python SDK) |
| MCP ↔ LangGraph bridge | `langchain-mcp-adapters` |
| Paper source | arXiv API |
| Configs and model cards | `huggingface_hub` |
| Model code | Hugging Face Transformers source / GitHub |
| PDF parsing | PyMuPDF (or similar) |
| Schemas | Pydantic |
| Knowledge base | SQLite (structured findings) + optional Chroma (semantic search over notes) |
| LLM (development) | Local model via Ollama (free, for iterating) |
| LLM (final evals/demo) | Claude Haiku via API, with a spending limit set |
| UI (stretch) | Streamlit |
| Experiment sandbox (stretch) | Docker, or a free GPU notebook |

Check current docs for LangGraph, MCP, and `langchain-mcp-adapters` before using them; they change quickly. Pin versions in `requirements.txt`.

## Core data schema

Every finding is stored in a fixed structure so models can be compared directly. Starting point (refine together in Phase 3):

```
Finding
- model_name, model_version, organization, release_date
- topic                      # e.g. "attention"
- variant                    # e.g. "GQA", "sliding window + global"
- parameters                 # dict, e.g. {"num_kv_heads": 8, "window": 1024, "local_global_ratio": "5:1"}
- motivation                 # why they chose it, per the source
- reported_results           # what improved, with numbers if given
- ablations                  # what they compared against and the outcome
- abandoned_approaches       # tried and dropped, with stated reasons
- inherited_from             # earlier model or paper the idea came from
- sources                    # list of {type: paper|config|code|model_card, url, location}
- verification_status        # verified | unverified | conflict
- conflict_notes             # e.g. "paper says 4:1, config shows 5:1"
- confidence                 # high | medium | low
```

Separate table for my own experiments:

```
MyExperiment
- date, topic, setup, what_i_tried, result, notes, related_findings
```

## Architecture

```
User question
     ↓
[Planner] → sub-questions + list of models + what to look for
     ↓  fan-out (one branch per model, in parallel)
[Per-model research subgraph]
   gather (paper, config, code, model card)
     → extract (fill Finding schema)
     → verify (cross-check paper vs. config vs. code)
          ↺ loop back to gather if evidence is missing or conflicting (step-capped)
     ↓  fan-in
[Synthesizer] → comparison table, trends, lineage, abandoned ideas, disagreements
     ↓
[Knowledge base] ← store findings     [Report] → markdown with citations
```

### MCP servers and tools

| Server | Tools |
|---|---|
| arXiv | `search_papers`, `get_paper_metadata`, `get_paper_text`, `get_paper_section` |
| Hugging Face Hub | `get_model_config`, `get_model_card`, `search_models` |
| Code reader | `get_model_source`, `search_in_source` |
| Knowledge base | `store_finding`, `query_findings`, `get_model_findings`, `log_my_experiment`, `query_my_experiments` |

The knowledge base server should also work on its own in Claude Desktop, so I can query my research from any chat.

### Agent roles

- **Planner:** turns a vague topic into sub-questions, a model list, and a checklist of fields to fill.
- **Retriever:** decides which source best answers each field (paper vs. config vs. code) and fetches it.
- **Extractor:** fills the Finding schema strictly from fetched text, never from memory.
- **Verifier / critic:** checks each claim against at least one other source, marks conflicts, and sends weak findings back.
- **Synthesizer:** builds cross-model views only from verified or clearly labeled findings.

## Rules for sources and claims

- Every claim needs a source with a specific location (section, table, config key, or file and line).
- Prefer primary sources: papers, tech reports, configs, code, official model cards. Blogs only as pointers, never as evidence.
- Never fill a field from model memory. If a source doesn't say, the field is `unknown`.
- Conflicts are surfaced, not resolved silently.
- Respect source terms: store links, short extracted facts, and my own notes, not full copies of papers.

## Evaluation

- **Ground truth:** I hand-label 8–10 models for the attention topic (variant, key parameters, one or two key ablation findings, each with a source).
- **Metrics:** field-level extraction accuracy, citation correctness (does the cited location actually support the claim?), conflict detection rate (plant a few deliberate errors and see if the verifier catches them), cost and time per model.
- **Baseline:** a plain "search and summarize" agent with no schema, no verification, and no memory. Compare on the same ground truth.
- **Generalization check:** run a second topic (e.g. positional encodings) with no code changes and spot-check the results.

## Phases

### Phase 0: Setup (half a day)
Repo structure, virtual environment, `requirements.txt`, `.gitignore`, empty `LEARNING_LOG.md`. Claude Code may scaffold all of this.

### Phase 1: Raw agent from scratch (2–3 days)
Goal: understand the agent loop before any framework.
- **[I BUILD]** A minimal tool-calling loop with the plain LLM SDK and two real tools: arXiv search and fetch paper abstract.
- **[I BUILD]** Step limit, stop condition, and tool-error handling.
- Checkpoint: I can explain the reason → act → observe cycle and what happens when a tool fails or returns junk.

### Phase 2: MCP servers (about 1 week)
- Start with the arXiv server only. Test it with the MCP Inspector, then in Claude Desktop.
- **[I BUILD]** Tool definitions, input schemas, and descriptions for the arXiv server.
- Then the Hugging Face and code-reader servers. Claude Code may help with boilerplate after I've built the first server myself.
- Checkpoint: I can explain how an MCP client discovers and calls tools, and why tool descriptions affect agent behavior.

### Phase 3: Knowledge base and schema (3–4 days)
- **[I BUILD]** Pydantic models for Finding and MyExperiment.
- **[I BUILD]** SQLite storage and the knowledge base MCP server.
- Checkpoint: I can explain why structured findings beat free-text summaries for comparison.

### Phase 4: Single-model pipeline in LangGraph (about 1 week)
Goal: research one model end to end.
- Step 1: LangGraph's prebuilt ReAct agent with my MCP tools via `langchain-mcp-adapters`.
- Step 2: **[I BUILD]** Replace it with a custom subgraph: gather → extract → verify, with a conditional loop back to gather.
- **[I BUILD]** The extraction prompt and structured-output handling.
- **[I BUILD]** Verification logic: compare paper claims with config values and code.
- Checkpoint: I can explain why verify is a separate node and what stops it from looping forever.

### Phase 5: Planner, fan-out, and synthesis (about 1 week)
- **[I BUILD]** Planner node producing sub-questions and a model list.
- **[I BUILD]** Parallel fan-out over models (LangGraph map-reduce / `Send`) and fan-in.
- **[I BUILD]** Synthesizer producing a comparison table, trends, lineage (`inherited_from` graph), abandoned ideas, and disagreements.
- Add checkpointing so long runs can pause and resume.
- Checkpoint: I can explain how state flows through the fan-out and fan-in, and what checkpointing buys us.

### Phase 6: Evaluation (about 1 week)
- **[I BUILD]** Ground-truth file for 8–10 models.
- **[I BUILD]** Eval runner and metrics.
- **[I BUILD]** The plain search-and-summarize baseline.
- Plant deliberate errors to test the verifier.
- Do development runs on the local model; final runs on Claude Haiku.
- Checkpoint: I can explain where the agent fails, why, and what the baseline comparison shows.

### Phase 7: Memory, personal context, and watch mode (about 1 week)
- **[I BUILD]** Reuse: a new question checks the knowledge base before re-researching a model.
- **[I BUILD]** My experiment log, and synthesis that connects my results to published findings.
- **[I BUILD]** Watch mode: check for new papers or models on a topic, research only what's new, and report the differences.
- Checkpoint: I can explain the tradeoffs of reusing stored findings vs. re-fetching (freshness vs. cost).

### Phase 8: Experiment runner (stretch)
- The agent proposes a small experiment (e.g. GQA vs. MHA on a tiny GPT trained on TinyStories), writes the code, and runs it in a sandbox.
- **Guardrails:** human approval before every run, compute and time budget caps, sandboxed execution, and every run logged.
- Results go into the knowledge base next to published findings, labeled as my own.
- Checkpoint: I can explain how the guardrails prevent runaway cost or unsafe actions.

### Phase 9: Polish (stretch)
- Streamlit UI: ask a question, watch the research progress, browse the comparison table and lineage graph.
- README with architecture diagram, eval results, and a demo GIF.

## Suggested repo structure

```
papertrail/
├── CLAUDE.md
├── LEARNING_LOG.md
├── README.md
├── requirements.txt
├── data/                  # gitignored: cached papers, configs, SQLite db
├── schemas/               # Pydantic models
├── mcp_servers/
│   ├── arxiv/
│   ├── huggingface/
│   ├── code_reader/
│   └── knowledge_base/
├── agent/
│   ├── raw_loop/          # Phase 1 from-scratch agent
│   ├── nodes/             # planner, retriever, extractor, verifier, synthesizer
│   ├── subgraphs/         # per-model research subgraph
│   └── graph.py           # main LangGraph graph
├── evals/                 # ground truth, runner, baseline, results
├── experiments/           # stretch: sandboxed experiment runner
└── ui/                    # stretch: Streamlit
```

## Cost rules

- Default to the local Ollama model during development.
- Cache every fetched paper, config, and code file locally so repeated runs don't refetch.
- Use the paid API only for final eval runs and the demo.
- Warn me before running anything that will make many paid API calls.

## Definition of done

- Asking "How are recent models handling attention?" produces a cited comparison table, trends, lineage, abandoned ideas, and disagreements for at least 8 models.
- Every stored claim has a specific source and a verification status.
- Eval results show accuracy against ground truth and a clear comparison with the baseline.
- A second topic works without code changes.
- The knowledge base persists across sessions and is queryable from Claude Desktop.
- `LEARNING_LOG.md` is complete, and I can explain every component without notes.
