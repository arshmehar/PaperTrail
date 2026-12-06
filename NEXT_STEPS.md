# Next Steps

Updated 2026-12-06. Tick items off as you go. The full phase plan is in `CLAUDE.md`.

## Now: finish Phase 1 (raw agent loop)
- [ ] Answer the 3 checkpoint questions (stop condition, error handling, why the whole `messages` list is resent each call).
- [ ] Try `think=True` vs `think=False` in `agent/raw_loop/agent.py` yourself and pick the default. With thinking off, the model answered the bad-id question from memory.
- [ ] Fix the wrong-paper answer to "who introduced GQA" (it cited QCQA, 2406.10247, instead of 2305.13245) by changing **only** the system prompt or tool descriptions, not the loop. Write down what worked in `LEARNING_LOG.md`.
- [ ] Try the "memory is a lead, never evidence" wording in the system prompt and see whether search queries get better.
- [ ] Optional: chat mode. Keep `messages` between questions so follow-ups work. Fix the "answered from memory" warning so it doesn't fire when earlier tool results are already in the history.
- [ ] Push to GitHub.

## Next: Phase 2 (MCP servers, starting with arXiv)
- [ ] Claude explains MCP: client vs server, how tools are discovered, how calls travel.
- [ ] Claude checks the current `mcp` SDK docs and pins the version in `requirements.txt`.
- [ ] **[I BUILD]** `mcp_servers/arxiv/`: tool definitions, input schemas and descriptions for `search_papers`, `get_paper_metadata`, `get_paper_text`, `get_paper_section`. Reuse `agent/raw_loop/arxiv_client.py`.
- [ ] Claude writes the PDF-parsing utility (PyMuPDF), which `get_paper_text` / `get_paper_section` need. The parsed text is cached in `data/`.
- [ ] Add an arXiv category filter (e.g. `q-bio.GN` vs `cs.CL`) to the client, replacing the marked shortcut. Needed for scoping by domain.
- [ ] Test with the MCP Inspector, then in Claude Desktop.
- [ ] Checkpoint questions.

## Design decisions parked from the 2026-12-05 discussion
| Question | Where it lands |
|---|---|
| Scope by domain (bio/genomic vs. language) and by property (long context) | Phase 3: add a `domain` field to Finding. Phase 5: the planner turns question limits into filters |
| When to stop researching a model | Phase 4: stop when every Finding field is filled with a source or marked `unknown`, not when the model feels done |
| "Never tried before" questions | Phase 4/6: a fixed search budget. Report "not found in what we searched" plus the list of queries tried |
| Model memory | Phase 4 extraction prompt: memory may suggest where to look, but evidence must come from a fetched source |
| Follow-up questions | Phase 5: a router node (answer from state vs. start new research). Phase 7: check the knowledge base before researching again |
| Which models and versions go in the ground truth | Phase 6: confirm with Arsh before labeling |
