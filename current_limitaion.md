# Campaign agent limitations

See the [milestone tracker](PROJECT_TRACKER.md). Times are IST. Strike through an item only after verification and append the date, milestone and fix.

## Agent pilot | 13 December 2026

- ~~No model-driven harness available.~~ M9 — Added LangChain create_agent and seven callable tools. Tested with scripted responses.
- **Open** — Live OpenAI and Gemini model IDs, free access and tool selection quality remain unverified. The earlier 500-row preview is deterministic.
- **Open for interactive pilots** — Free-form model prose can contain unsupported claims. The scored runner uses calculated facts to build the rationale.
- ~~Missing tool selections could stop the scored agent.~~ M11, 13 Dec — The executor adds mandatory evidence checks and records their origin. Tested with omitted comparison and experiment selections.

## Step 1 · Evidence retrieval

- ~~Six catalog rows appeared to have missing assets.~~ 20:20, M2 — Splitting multiline paths located all 88 files.
- ~~Future reports could affect historical decisions.~~ 20:33, M3 — Retrieval filters delivery, publication and limit effective dates by `as_of`.
- ~~Joining report families could duplicate spend.~~ 20:33, M3 — Each delivery carries separate lists of reports.
- ~~Peer placements could enter the client budget.~~ 20:33, M3 — Peer retrieval is optional and peer scopes cannot receive funding.
- ~~Reading the database could alter kickoff files.~~ 20:33, M3 — SQLite opens source files read-only and locks the indexed memory copy after loading.
- ~~Peer benchmarks still need checks for comparable goals, audiences and measurement windows.~~ M10, 13 Dec — Verified benchmark filtering and replay checks against the supplied references.
- **Open** — All tables must fit in memory.

## Step 2 · Metrics

- ~~Pending outcomes could be treated as zero.~~ 20:51, M4 — Separate statuses preserve missing counts and measured zeros.
- ~~A newer dashboard could override the required signed review.~~ 20:51, M4 — Signed seven-day requests filter definitions before snapshot selection.
- ~~Rounding could change a pass into a fail or vice versa.~~ 20:51, M4 — Check raw counts against the limit before displaying rounded rates.
- ~~Averaging ratios could distort pooled results.~~ 20:51, M4 — Sum spend and counts first and reject incompatible windows or definitions.
- ~~Missing value columns blocked net-value calculations.~~ 20:51, M4 — Read supplied per-ad terms and signed booking records, including incentives.
- **Open** — Pattern matching may miss unfamiliar wording. Tied latest snapshots remain unavailable.
- ~~Unsettled and revised treatment blocks prevented arm reconstruction.~~ M6, 12 Dec — Preserved pending outcomes in `case_58` and applied the signed returns correction in `case_161`.

## Step 3 · Budget optimization

- ~~Funding could exceed local capacity or use superseded caps.~~ 21:54, M5 — Apply current limits, track remaining scope spend and reconcile the balance.
- ~~Partial purchases could violate fixed booking terms.~~ 21:54, M5 — Compare affordable whole blocks using projected outcomes or net value.
- ~~Overlapping packages could be purchased twice.~~ 21:54, M5 — Enumerate compatible options and enforce combined and local uninstall limits.
- ~~A pending audit could hide the worst possible rate.~~ 21:54, M5 — Bound unresolved misroutes for the supplied fixed-cohort requests.
- **Open** — Divisible spend assumes constant returns. Fulfillment capacity uses historical cost per outcome.
- ~~Separate ad caps missed a joint spending ceiling.~~ M6, 12 Dec — Enforced the latest effective shared cap in the 18 matching requests.
- ~~Missing creative clearance left 46 decisions unresolved.~~ M7, 12 Dec — Checked asset observations, playback windows, CTA and copy. Also applied 20 placement rules from question text.
- ~~Provisional empty plans needed review.~~ M7, 12 Dec — Reviewed five remaining holds after creative integration. See the tracker for the underlying reasons.
- **Open** — Case 595 conservatively withholds the Nashik booking due to a conflicting Waluj footer. No crop permission is specified.
- **Open** — Media evidence consists of reviewed stills and sampled frames. Audio levels were checked, without speech transcription. Changed files require new review.
- **Open** — Bundle decisions need the same candidate rejection explanations as ordinary allocations.

## Integration and submission

- ~~Completed comparisons lacked arm-level accounting.~~ M6, 12 Dec — Matched all 210 assignments in 98 comparisons and kept four refill cohorts separate.
- ~~Test prices and timing were unchecked.~~ M6, 12 Dec — Priced 22 tests against rollout balances, checking inventory and result dates where quoted.
- ~~30 served presentations lacked visual context and follow-ups.~~ M7, 12 Dec — Matched reviewed facts to observed windows and built 30 single-change proposals from funded versions.
- **Open** — Independently check causal wording and proposal quality. Language detection and placement rules cover the observed request patterns only.
- **Open** — All 40 tests pass, including 37 worked allocations and 500 baseline budget checks. Independent evaluation of scored decisions and citations remains pending.
- **Open** — Generate the CSV through the API, capture traces, produce both reports, verify clean reproduction and package the three submissions.
- **Open** — Confirm the official deadline, any additional runtime rules and the remaining time. Complete demo and interview preparation.

## Alternative allocation algorithms

- **Simplex** — Optimize divisible spend when several linear constraints interact.
- **Branch and bound** — Search mixed fixed and divisible bookings while pruning options that cannot win.
- **0/1 knapsack dynamic programming** — Select multiple indivisible bookings within a discrete budget.
- **Minimum-cost flow** — Route spend across markets and ads with shared capacity limits.
- **CP-SAT** — Enforce mutually exclusive packages and conditional booking rules.
- **Water filling** — Allocate spend across independent channels with diminishing marginal returns.

## Milestone 8 | 2026-12-12T23:58:33.5427536+05:30
- ~~No executable workflow or trace~~ LangGraph recorded 3154 events in the 500-case preview.
- ~~Model-directed tool selection was missing.~~ M9, 13 Dec — Added a separate LangChain pilot. Live verification remains open.

- ~~Single-case live launcher only.~~ 2026-12-13T00:23:37.9536334+05:30 Added live.py with per-case checkpoints. Live recovery and provider quotas remain unverified.

- ~~No verified autonomous tool execution.~~ 2026-12-13T01:04:04.2650681+05:30 Groq completed five tool calls and financial validation on case_161. Rationale precision and full-run quota remain open.

## M10–M14 2026-12-13T01:35:39.8480530+05:30
- ~~Three empty delivery scopes lacked trace explanations.~~ Explicit exclusion reasons verified for all three.
- ~~Full-run quota and scored execution unresolved.~~ 20 Groq batches covered 500 requests using 59,338 tokens. Batch mode uses one planning pass, with required recoveries in 57 cases.
- ~~No scored evaluator, trace or usage report.~~ Verified all 500 traces, reports and exact offline replay. Five conservative holds remain flagged.

## M15–M16 | 2026-12-13T02:10:42.8415521+05:30
- ~~Interactive questions required a fixed request alone.~~ Local scenario questions now work within a selected brief or new validated campaign CSV. Scope, objectives and supported intents still apply.
- ~~No browser memory or upload workflow.~~ Per-chat IndexedDB storage verified across reloads. Clearing browser storage deletes local conversations.
- Groq chat parsing tested offline only. New campaign uploads support settled aggregates, one percentage limit and two objectives. No media ingestion or multi-user hosting.

## 2026-12-13T02:43:36.8986694+05:30 Autonomous chat
- ~~Browser chat used optional Groq parsing and templated responses.~~ Replaced with one live Groq agent, verified on the Nike and uploaded CSV scenarios. Tool activity persists in browser memory.
- Tool observations may include uploaded values and are bounded at 5400 characters. Chat requires Groq availability and free quota. Numeric overrides still require explicit supported parameters. The validator checks allocations, not every generated statement.

## 2026-12-13T11:42:19.5933133+05:30 M22
- ~~Partial per-ad creative traces could pass.~~ Exact creative coverage and duplicate detection added with a case_37 regression.
- ~~Chat and uploads lacked scored decision checks.~~ Active-scenario checks now validate original arm assignments, outcomes, constraints, bookings, creative citations and test costs. Explicit prose conflicts trigger a correction. Arbitrary prose is not fully verified.
- ~~Five uninvestigated full holds.~~ All confirmed against records and relevant assets. Automated flags retained for transparency.
- Shared replay still supplements independent checks. Hash checks for all 88 input assets establish file identity. Semantic observations use reviewed annotations. New uploads support CSV aggregates only.

## M23-M29
- ~~Changing briefs requires a fresh conversation.~~ Campaign switches now isolate context within a thread.
- ~~Only settled CSV uploads are usable.~~ Local planning supports text briefs, copy and opt-in creative review.
- ~~No runtime vision for new assets.~~ Consented still and sampled MP4 inspection added. Color and object count errors require human verification. No audio.
- ~~Uploaded rows require USD.~~ Explicit INR headers and tool-derived INR summary added. No exchange rates.
- Routing uses heuristics. Planning is rule-based and does not interpret arbitrary business restrictions or determine statistical power. Scored creative evidence still uses reviewed observations.

- ~~One pilot test only.~~ M30 added weighted channel experiments and a separate creative test. Drafts accept acquisition ceilings, but optimization still requires percentage evidence. Intent classification is opt-in for unresolved questions.

- ~~Sidebar menus opened only intake forms or current reports.~~ M31 added saved source, analysis, proposal, creative and trace views. Preview requires completed scored artifacts.

- ~~CSV import requires exact template column names.~~ Explicit source-column mapping and pre-save validation are available.
- Audit reruns operate on saved scored traces. Workspace records remain browser-local. Export supports TXT, CSV and JSON. Experiment statuses track external work entered by the user.

- 2026-12-13T15:48:10.803347+05:30 Scored model contribution. Experimental rationale focus changed six audited explanations in a live pilot while preserving every other field. Full-run integration and validation remain open.

- ~~Model-selected tools did not affect any of the 500 output rows.~~ Model-selected evidence now changes each scored rationale. Deterministic checks still govern all financial decisions.
