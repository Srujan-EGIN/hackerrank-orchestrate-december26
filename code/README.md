# Campaign allocation agent

Use Python 3.12. Extract the solution into a directory named `code` beside the supplied `dataset` directory. Run these commands from their parent directory. The original CSVs, campaign briefs, SQLite files and media stay in the supplied dataset. No separate database server is needed.

## Setup and reproduction

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r code/requirements.txt
```

Regenerate the submitted CSV using the recorded Groq plans, with no API key or network inference.

```powershell
.\.venv\Scripts\python.exe -B code/scored.py --replay
```

Replay uses the recorded model choices. It retrieves the original records, executes the tools, assembles every decision and runs the evaluator again. It reads no previous allocation CSV or verdicts. Run in a writable checkout. Successful runs replace output.csv at the root and the reports and traces in code/evaluation.

If the bundle contains `evaluation/focus.jsonl`, replay also reconstructs the evidence cards and verifies every saved model choice against its original batch input. The choice leads the rationale with a relevant, cited observation while preserving the checked allocation, guardrails, and underlying records. The evaluator verifies the rendered explanation and the audit checks that each choice came from the recorded model response. The usage report includes both stages.

For fresh model planning, use a clean checkout with GROQ_API_KEY in the process environment or a private .env alongside code/. Confirm Groq Free with no paid overage first. This command sends groups of client questions and case IDs to Groq. It never forwards the SQLite databases or media files.

```powershell
.\.venv\Scripts\python.exe -B code/scored.py --groq-free
```

The command resumes matching model checkpoints under .runs/planning. Run only one planner at a time. To keep the submitted traces intact, use a separate checkout for new planning. The model may change its choices even at temperature zero. Without flags, scored.py uses complete local planning checkpoints and makes no new model calls.

## Workflow

### Interactive campaign workspace

Run `python -B code/serve.py` from the parent directory in the project environment. Open [AdGrove](http://127.0.0.1:8765) in a browser. Only the loopback interface is served. Use Ctrl+C to stop the server. The app is intended for a local, single-user demo.

Choose a brief with New chat. Each supplied brief establishes eligible placements, a reporting cutoff, an objective and booking rules. Ask “Compare the ads”, “Make the budget $300”, “Set the limit to 11%”, “What changed?” or “Why ad_173?” on the Nike California example. Scenario limits are hypothetical. The allocation tools keep the original placement caps and reported evidence. Use Reset assumptions to restore the initial settings.

For a new campaign choose Upload campaign and download the CSV template. Supply up to 200 settled ad and market aggregates in a UTF-8 CSV under 300 KB. Each row is independently eligible. Enter nonnegative USD caps, positive spend and a secondary numerator and denominator. The latest reporting date sets the cutoff. Uploaded campaigns support cost per outcome or maximizing qualifying outcomes, one percentage constraint and divisible spending. Data for each placement must already be deduplicated. This flow does not infer creative approvals, experiments or contracts from a CSV.

The browser stores conversations, CSV data and previous results in IndexedDB for this origin. Each question sends the selected brief ID or uploaded campaign and the active scenario to the local Python API. Deleting a chat removes its local record, including its attached CSV. Other chats created from that upload keep separate copies. A browser profile or port change creates a separate workspace.

The chat requires a server-side GROQ_API_KEY for the confirmed Groq Free project. There is one chat workflow. LangChain's create_agent sends the question, scenario and up to three recent exchanges to GPT-OSS 120B. The model selects campaign tools, receives their observations and writes the answer. The CSV file is parsed on this device. Tool observations can include uploaded campaign values. Only use data you may share with Groq.

The API streams newline-delimited JSON from /api/ask. The browser translates these events into campaign checks. Expand a check for supporting facts, or save a text report with the recommendation, allocation and sources. Technical event details stay in the API stream and saved chat records. Large observations are truncated at 5,400 characters. The agent must request rollout, completed comparisons and reference checks where applicable. One correction is permitted for missing evidence. Eight model attempts per turn include quota retries. Provider failures stop the investigation. The financial validator checks allocation data. Generated prose still requires review. The scored CSV and batch pipeline are separate.

### Scored execution

1. planning.py batches up to 26 independent questions and asks Groq's openai/gpt-oss-120b for tools using a LangChain chat client. The response is a JSON map with one selection per case. A selects recorded comparisons, B reference checks, C creative inspection and D future experiments. Unknown tools, repeated codes, missing cases and duplicate keys are rejected. The planner spaces calls and allows two retries for malformed plans or transient errors. It records each attempt.
2. execution.py creates a new investigation for each case. The brief, performance and rollout tools are mandatory. Python executes the model's supplemental plan with LangChain tools, adds required checks detected in the evidence and records skips or recoveries. Models cannot select a different case or set funding amounts. In this mode the model selects inspections once. It does not receive the tool outputs for a second reasoning pass. Guardrails can lead different plans to the same allocation.
3. evidence.py indexes read-only SQLite snapshots in memory and filters reports by the request cutoff. metrics.py calculates the qualifying outcomes and secondary checks. allocation.py ranks eligible candidates subject to budget and placement caps and enumerates the discrete two-market alternatives. Creative checks use a hash-verified observation catalog. See MEDIA.md for its scope.
4. comparisons.py compares arms and separates mismatched cohorts. The experiment tools evaluate conditional proposals and available funds. Proposed test spending stays separate from booked spend. harness.py constructs the rationale and cited fields from calculated facts. Full budget holds require review.
5. evaluation/main.py independently checks the trace, retrieved reports, metric arithmetic, caps, comparisons, setup fees and timing. A separate replay uses shared domain rules to check the assembled fields. It cannot independently resolve every interpretation of the brief or verify the human accuracy of media annotations. The CSV writer checks exact fields, unique ID coverage, arrays of objects, round-trip values and finite numbers before publishing.

## Audit files

See [reviewed holds](evaluation/hold_review.md) for the five conservative decisions. The automated status stays visible after review.

The scored evaluator checks per-ad trace coverage, original comparison assignments, claimed outcome differences, and both market and combined caps where required. Chat and CSV requests run the same structured decision checks against the active scenario before returning an answer. They do not replay the original scored brief against a user's changed budget. A separate check flags unknown catalog ad IDs, some explicit funding instructions and reported unspent amounts for one correction. Free-form wording and subjective creative interpretation still require judgment.

Run `python -B code/scored.py --audit` from the parent directory to verify the existing CSV, trace coverage, tool selections and both reports offline without rewriting them.

- evaluation/planning.jsonl contains raw planning prompts, responses and provider usage per attempt. Batch numbers start at zero.
- evaluation/traces.jsonl contains one line per case with its batch, selection, tool arguments, reasons, observations, decision and verdict.
- evaluation/evaluation.md lists case verdicts and reasons. FAIL blocks publication. REVIEW highlights a decision that needs human judgement.
- evaluation/usage_report.md covers the scored planning calls, including per-request averages and estimated cost. Both reports identify the CSV by SHA-256.

Run the offline checks with `python -B -m unittest discover -s code` using the project environment. AGENT.md describes separate interactive pilots. main.py and live.py are development previews.

## AdGrove demo and browser checks

1. Choose Try the Nike campaign. Expand a check while it runs. The server streams tool events and a final answer. A successful HTTP status alone does not establish completion.
2. Compare Ad 92 with Ad 173. Check the return rate against the limit before comparing cost. Open the sources and save the report.
3. Ask “What if the budget is $225?” Confirm that the answer respects the original limits. Reload to show browser history. Start a new chat to clear conversation context.
4. Explain that Stop waiting ends the browser request. The server may already have used quota. Retry is manual.

With the local server running, Chrome installed and playwright-core available to Node, run `node code/test_workspace_browser.cjs`. For this checkout's isolated browser tools, set `$env:NODE_PATH="$PWD\.runs\browser-check\node_modules"` first in PowerShell. The suite uses controlled responses for stream and memory checks, and the real API for malformed CSV validation. It does not establish live model quality.

## Interactive campaign extensions

Start code/serve.py and open http://127.0.0.1:8765. Ask for case_161, then switch to case_36. The picker narrows ambiguous references by brand, title terms and region. Matching is heuristic. Select a specific brief if the market, budget or cutoff differs. Only turns after the latest switch enter agent memory.

Choose Plan a new campaign or inspect a creative. A local form accepts a short text brief and a user-set pilot ceiling. The browser divides the pilot cap among comma-separated channels and an optional creative test using equal or user-entered positive weights. Each test has two equal arms rounded down to whole minor units. Unused fractions stay reserved. This assumes separate production funding. Check timing, sample size, constraints and production costs before execution. The rules do not validate free-text restrictions or estimate lift. Nothing is booked. Use Import settled results to enter the actual remaining budget and eligible aggregate rows. The draft objective is cost per outcome with a percentage guardrail, a maximum cost or both. CSV optimization still requires measured guardrail counts. A maximum acquisition cost sets the placement cap to zero if spend exceeds the ceiling times qualifying outcomes.

For INR change both spend_usd and cap_usd headers to spend_inr and cap_inr. The existing calculator operates in nominal units. Internal _usd keys remain for compatibility. There is no FX conversion. INR prose comes from tool totals. Original scored inputs stay USD.

Drafts, reviewed notes, sample digests and uploaded performance data are saved in this browser. Switching retains earlier sources. Delete each conversation holding a copy to remove it. Draft text stays local. The results import sends the explicitly submitted fields and tool data through the existing Groq chat workflow. Only consented preview frames are sent for visual inspection. See MEDIA.md. No interactive calls enter scored usage reports.

Campaign discovery matches catalog identifiers, client names and product words in the campaign descriptions. For unresolved requests the user can opt in to send the current question alone for structured intent classification. This does not authorize spend. Reports serves the existing scored output.csv and Evaluation links to the evaluator verdicts. No public research or ad publishing is connected.

## Starter workspace

After replay, open http://127.0.0.1:8765/. On the first successful visit the main workspace adds one saved scored decision per campaign, three labeled sample proposals and a sample CSV. Existing conversations and imports stay available. The app remembers the seed so deleted examples stay deleted. Loading examples uses saved artifacts and consumes no model quota. Earlier visits to the isolated demo can still use their old URL and browser storage.

## Campaign workspace views

Open Campaigns to find a brief, then select View campaign evidence or Preview budget. Budget scenarios re-run the existing optimizer and checks locally with explicit budget, market and guardrail settings. Save a scenario to its own chat. Data Sources accepts the supplied template or an explicit column mapping and validates all required rows before saving them in this browser. Use Creative Studio to compare eligible assets, copy and measured placement outcomes at the brief cutoff. Add an image or video through the existing consent-based vision workflow.

Use Evaluation & Audit to check all saved scored requests, one campaign or a selected request. The evaluator checks the saved decision and recorded trace against source evidence. Reruns consume no model quota. Reports & Exports creates TXT, CSV or JSON business reports from a saved analysis and also links to the required submission CSV. Approval and external experiment statuses are user-entered. Campaign drafts, mapped imports, scenarios and audit history use browser storage.

PDF is the default for business report downloads and chat Save report. Reports include the saved recommendation, budget summary, selected results and evidence sources. Generation runs locally with ReportLab and makes no model call. Choose TXT, CSV or JSON in Reports & Exports when needed.

## Experimental scored rationale pilot

Run `python -B code/focus_pilot.py --groq-free --cases 6` with a verified submission ZIP and the confirmed free Groq project. One model call chooses the most relevant audited evidence card for each sampled challenge request. Only existing comparison, experiment or creative evidence can be added. The evaluator reconstructs the selected card from the source replay and rejects invented facts or changes to the underlying plan. Pilot ledgers and verdicts are saved under .runs/focus-pilot-* and do not participate in submission generation.
