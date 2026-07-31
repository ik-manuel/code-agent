# Tool-Using Agent (Python, No Framework)

A tool-calling agent built from scratch in raw Python — no CrewAI, no LangChain — that explores a real project directory, reads files, optionally searches the web, and either writes a saved markdown report or answers directly, depending on how the task is phrased.

Built as Week 16 of a 24-week AI Engineering roadmap. Every architectural decision below was driven by a real bug hit while building this, not by following a tutorial.

## Why this repo exists

Week 16 was already completed once, using the CrewAI YAML scaffold pattern: **[github.com/ik-manuel/tool-using-agent](https://github.com/ik-manuel/tool-using-agent)**. That version worked, and it's a legitimate build.

This is the same week, rebuilt from zero, deliberately without a framework. The goal wasn't a second attempt at the same result — it was to prove the *mechanics* CrewAI was handling underneath its YAML config are actually understood: the tool-call dispatch loop, error recovery when a tool call fails or a model hallucinates a parameter, and context management when a conversation grows past what the model's rate limits allow. None of that is visible when a framework manages it for you. All of it had to be built, broken, and fixed by hand here — which is where most of the lessons documented below came from.

Framework fluency is replaceable in a week on the job. Understanding what the framework is actually doing underneath isn't — that's the actual reason this got rebuilt instead of left as done.

> **v1.0 tag:** `v1.0-tool-agent` — this README describes that snapshot. `main` may have moved on to code-editing capability since.

---

## Why no framework

Frameworks like CrewAI hide the exact mechanics this week was meant to teach: tool-call dispatch, error recovery, and context management. Building the ReAct loop by hand — the same way it was built in raw PHP for an earlier week — means the mechanics are understood before any framework's abstractions are trusted. It also means the code reads like an implementation, not a YAML configuration.

## Architecture

```
┌──────────────┐
│  main.py      │  interactive CLI: project path + task
└──────┬───────┘
       ▼
┌──────────────────────┐
│  agent.py              │  the ReAct loop:
│                        │  call_llm → tool_calls? → dispatch → repeat
└──────┬────────────────┘
       ▼
┌──────────────────────┐
│  providers.py          │  provider adapter (Groq / Ollama)
│                        │  normalizes responses IN, builds
│                        │  provider-specific messages OUT
└──────┬────────────────┘
       ▼
┌──────────────────────┐
│  tools.py              │  list_directory, read_file,
│                        │  write_report, web_search
└──────────────────────┘
```

## Tools

| Tool | Purpose | Key safety constraint |
|---|---|---|
| `list_directory` | Walks a project directory | Skips `.env`, `.git`, `node_modules`, `vendor`, etc. Returns **full absolute paths only** |
| `read_file` | Reads a single file | Extension whitelist, size cap, truncates large files with an explicit `[TRUNCATED]` marker |
| `write_report` | Saves a timestamped markdown report | Only called when the task explicitly asks for a saved file |
| `web_search` | Live Tavily search | Only called when the task needs current/external information |

## Provider adapter

The agent runs against **Groq** (hosted, OpenAI-compatible tool-calling) and **Ollama** (local) behind one interface. Switching providers is a single argument:

```python
agent(user_query, provider="groq")
agent(user_query, provider="ollama")
```

This required two functions per provider, not one — a lesson learned the hard way. Parsing each provider's response into a common shape is only half the adapter; **building each provider's expected message format back up** for the next request is the other half. Skipping the second half produced a `pydantic.ValidationError` the first time Ollama's own SDK tried to re-validate a Groq-shaped message on iteration 2.

## Dual-mode output

The same agent either **saves a report** or **answers directly**, based on task wording — no separate code path, no mode flag. This is driven entirely by the `write_report` tool description and a system-prompt instruction covering both branches. Verified with two contrasting runs: *"write a report.md"* → file saved, confirmation only in chat. *"just tell me your top 3 suggestions"* → full analysis in chat, zero files touched.

## Design decisions that were reversed, on purpose

**Context clearing was built, tested, and removed.** The first real problem hit was `413 Request Too Large` from Groq's TPM cap once files accumulated in context. The first fix was a sliding-window clearing function — stub old tool results once more than N accumulate. It worked against the crash, but introduced a worse problem: the model would forget it had already read a file once its result was cleared, and re-read it, sometimes the same file 5+ times in one run (`thrashing` — a documented failure mode in production agent research, not a bug unique to this build).

Given this project's actual scope — 5 to 15 files, not a large repo — the fix that stuck was simpler than clearing: a **system-prompt exploration budget** ("read at most 10 files, don't re-read one you've already read") combined with a **generous but bounded truncation cap** on `read_file`. Zero repeats, zero crashes, far less code than clearing needed. The lesson: match the fix to the actual scale of the problem — a context-compaction pipeline is the right answer for a large-repo coding agent (Cursor, Claude Code); it's the wrong answer for a small-project analysis agent, and building it anyway would have been solving a problem this project doesn't have.

**Dispatch-level error handling, not per-tool only.** Every tool has its own `try/except` for its own logic — but a separate `try/except` also wraps the dispatch call itself in `agent.py`. This mattered because the model hallucinated a tool parameter that doesn't exist (`max_bytes` on `read_file`) mid-run, which fails at Python's argument-binding step, *before* the tool's own function body — and therefore before that function's own error handling ever runs. Without a boundary-level catch, one hallucinated parameter crashed the entire agent and discarded everything accomplished in the run so far. With it, the error becomes a tool result the model can read and self-correct from on the next iteration.

**Path grounding stays absolute everywhere.** `list_directory` returns absolute paths deliberately — the tool description says so explicitly. Any place a relative path leaked through (`read_file`'s original file-label) was fixed to match, on the principle that every path the model ever sees should be reusable with zero inference required.

## Known limitations (documented, not fixed — deliberately out of scope for this build)

- `write_report`'s large tool-call argument is stubbed after execution to keep context lean, but only for the first call in a run. A hypothetical mid-run second `write_report` call would still carry its full argument uncleared. Not triggered by this agent's actual usage pattern; noted rather than solved to avoid engineering for a scenario that doesn't occur.
- No real pagination on `read_file` — truncation is a hard cutoff, not offset/limit based. Fine at 5–15 files; would need revisiting at a larger scale.
- Groq's free-tier rate limits (both per-minute and per-day) are real constraints during heavy iterative testing. A basic retry-with-backoff exists for the per-minute case; the per-day cap has no workaround besides waiting or switching to Ollama.

## Running it

```bash
uv sync
ollama pull gpt-oss:120b-cloud   # if using the local provider
python main.py
```

Requires `GROQ_API_KEY` and/or a running local Ollama instance, plus `TAVILY_API_KEY` for web search, in `.env`.