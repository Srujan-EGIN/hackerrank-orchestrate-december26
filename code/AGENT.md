# Model-directed pilot

The scored workflow is documented in [README.md](README.md). It uses batch planning and local tool execution.
This page describes the separate conversational pilot and development previews.

[agent.py](agent.py) uses LangChain's `create_agent` with seven Python tools. [pilot.py](pilot.py) uses OpenAI alone unless --gemini-model is supplied. [main.py](main.py) still runs the deterministic baseline when invoked directly. Existing 500-case previews came from that baseline.

## What the model controls

The model receives the request and a fixed system prompt. It chooses tools, their order and which ad IDs to inspect. Tool observations return to the model. Its final text becomes the proposed rationale. The pilot keeps the template rationale separately for comparison.

| Tool | Observation |
|---|---|
| client_brief | The campaign brief |
| performance | Per-delivery metrics, scope rules and visible experiment IDs |
| creative_details | Copy, CTA and matching reviewed media observations for one ad |
| rollout | Bookings, rejections, caps and remainder |
| recorded_comparison | Arm results and limits on interpretation |
| check_reference | Benchmark compatibility and peer ideas |
| experiment | Future test design, feasibility or reason to wait |

Python preloads the case and filters dated evidence. Retrieval signals and test designs still use rules. Dependent tools can compute the rollout internally. The model cannot supply SQL, choose another case, edit the dataset or override a dollar amount. The harness checks required tool calls before accepting a response. Financial validation does not establish that the model's prose is accurate.

## Provider and cost boundaries

Each provider gets at most six model rounds. On an OpenAI rate limit, connection failure or server error, an enabled Gemini fallback starts again with fresh case state. This can send campaign evidence to both providers. Authentication, invalid tool coverage and validation errors stop the pilot. There is no automatic switch to a baseline answer.

The pilot requires explicit confirmation of free access for each selected project. This flag records a user assertion and cannot enforce a provider's billing policy. Check model availability, credits and paid overage controls before using it. A rate-limit table alone does not establish free access.

Use an interactive terminal and enter keys only in the hidden prompts. Alternatively, configure OPENAI_API_KEY in the root .env or process environment. GEMINI_API_KEY is optional. Never pass keys on the command line or in chat. Keep tracing services disabled. Model and tool events are saved locally under .runs/agent/<case_id>/ alongside the preview. Missing token metadata is unknown, not zero.

## Offline checks

From the repository root, install code/requirements.txt into the project virtual environment, then run

    .\.venv\Scripts\python.exe -B -m unittest discover -s code -v
    .\.venv\Scripts\python.exe -B code/pilot.py --help

For a separate live metadata check, run `.\.venv\Scripts\python.exe -B code/check_keys.py`. Enter keys at the hidden prompts. This uses only model listing endpoints, does not save credentials and cannot establish billing status.

The tests use scripted model responses, including a simulated timeout. They exercise the LangChain tool loop without proving live model quality or inference cost. A live test requires the approved model IDs and account confirmation.

## Resumable live run

Run .\.venv\Scripts\python.exe -B code/live.py from the checkout. OpenAI is the default. Add --with-gemini only to enable fallback. Select a listed tool-capable model for each provider. Verify each selected account prevents paid usage before typing FREE. Review case_161 and type RUN to continue. Reuse the same command and model IDs after quota recovery. Keep inputs unchanged. Run one process at a time.

The runner saves validated case states and an append-only trace under .runs/live. It writes preview.csv only after 500 cases. Model responses can include several calls per case. Independent evaluation, usage reconciliation and final submission remain separate.

## Local and Groq pilots

Run .\.venv\Scripts\python.exe -B code/local_pilot.py after ollama pull qwen3:4b. The local pilot runs case_161 through the loopback Ollama server. It saves each attempt under .runs/local.

For Groq Free, set GROQ_API_KEY in the ignored root .env. Confirm the account is on the free plan before running .\.venv\Scripts\python.exe -B code/pilot.py --case case_161 --groq --confirmed-free. This sends case evidence to Groq using openai/gpt-oss-120b and writes .runs/groq/case_161. Neither pilot falls back to other providers.
