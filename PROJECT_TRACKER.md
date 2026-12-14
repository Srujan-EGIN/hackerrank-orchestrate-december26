# December challenge tracker
## Milestone 9 | 2026-12-13
ADR 008 approved direction: LangChain create_agent, OpenAI primary, Gemini fallback. Ask before any further direction or decision changes. Separate pilot preserves the earlier baseline. Seven tools and bounded provider switching tested offline. 40 tests passed. Live pilot pending model IDs and verified free access. No real inference or local model download. See [pilot notes](code/AGENT.md).
See [current limitations and fixes](current_limitaion.md) for open issues, dated resolutions and alternative allocation algorithms.
## Milestone 1 | 2026-12-12
Repository analysis complete. Architecture awaiting approval. No solution code or tests yet. Working budget 20 hours, start and hard stop unconfirmed. Live rules and weights unverified.

## Acceptance checklist
- [x] Inventory 500 distinct scored IDs, 30 campaigns, 37 matched sample plans, eight databases, 60 JPG and 28 MP4 files.
- [ ] Verify schema, joins, media decoding, allowed inference, API expectations and first sample end to end.
- [ ] Trace brief, scope eligibility, ad source, delivery, compatible snapshots by as_of, denominators, caps and request-specific terms. Test future reports, zero versus pending, mismatched windows and peer exclusions.
- [ ] Cover 418 cost, 30 volume and 52 net value requests. Verify allocations plus remainder equal budget and all limits hold.
- [ ] Ground creative claims, analyze both arms, check proposed tests against remaining funds and reporting dates. Include forecasts or bounds where requested.
- [ ] Exercise 37 samples and deliberately invalid plans. Independently replay all 500 scored traces and explain each verdict.
- [ ] Generate root output.csv via API, exact eight columns, five compact JSON arrays per row, UTF-8 LF, exact IDs. Fix source and rerun on failure.
- [ ] Package and clean-run code.zip with README, dependencies, prompts/config, scored traces and evaluation/{evaluation,usage_report}.md. Include calls, tokens and cost totals and averages for final run.
- [ ] Review completed session exports for secrets and package chat_transcript.zip with log.txt and agent-trace.zip after session close.
- [ ] Demo case_01 and rehearse cutoff, controlled comparisons, caps and evaluator independence.

## ADR 001 | Proposed
One Python agent with conditional tool calls, read-only SQLite, structured interpretation of questions and media, deterministic calculations and separate evaluator. Require cited inputs before accepting model claims. Rules alone risk missing free text. Model-only decisions risk arithmetic and citation errors. No orchestration framework, vector index or UI planned. Confirm model permission, cost ceiling and API contract before integration.

## Time boxes in hours
Analysis 1, design 1, environment and vertical slice 1, core 7, evaluation and full runs 4, targeted improvements 1, packaging and demo 2, interview 1, reserve 2. Drop optional improvements first.

## ADR 001 refinement | Pending approval
Use LangChain create_agent for the model/tool loop with structured output, bounded calls and transient retries. Keep eligibility, calculations, allocation validation, local trace export and independent replay in Python. Deep Agents adds planning, filesystem and delegation beyond current needs. Pilot case_01 with chosen provider and measure calls, cost and trace completeness before scaling. No installation or benchmark yet.
Provider update: OpenAI and Google keys available per user. Quotas and spend ceiling unknown. Proposed pilot on 10 varied sample cases before scaling.
Quota review: OpenAI screenshot shows 50 RPD per visible row. Second table shows 300 free RPD, provider/model and active quota unverified. Pilot grouped interpretation of five requests per call with separate case validation. No paid spend approved.
Confirmed constraint: free tier only (INR 0). No paid calls or automatic paid fallback. Verify free access before pilot.
Correction: 300 RPD applies to Transcribe 1. Withdraw 280-call estimate. Decision 1 is classification only. Verify free generative model quota before pilot.

## Milestone 2 | Read-only schema audit and case_01
Verified all 537 requests have deliveries. Route by case_id -> scope_id -> delivery_id and ad_id. Join limits on (scope_id, ad_id). Retrieve peer candidates separately by ads.campaign_id and ad_source, then check comparability. 2,110 client deliveries and 45 peer deliveries with null case_id. Three scopes without deliveries. Six multi-image catalog rows use line breaks. All 88 distinct paths exist. Video decoding remains unverified.

ADR 002 proposed: select evidence at cutoff separately for each report family before combining. 167 repeated delivery/event/stage groups and 76 repeated delivery/metric groups. Check definitions, dates and settlement before pooling. Across sample and scored client records, 54 outcome, 71 secondary and 116 limit rows are published after their request cutoff. 14 comparison arms span multiple deliveries.

Read-only sample check passed against sample_output.csv. Boston ab-test_01 video delivery_01 ($72/12, 3/25) fails 10% uninstall limit. Text delivery_02 ($72/8, 1/25) passes, scope_110 $70 restricted by ad-limit_01 to $55. Seattle delivery_03 ($90/15, 1/30) passes, scope_29 $110. delivery_04 ($90/9) secondary-report_04 pending June 5, settles June 8 after June 7 deadline. Exclude secondary-report_05. $180 - $55 - $110 = $15. video-segment_02 covers 3000-4000 ms, verify actual frames before citing visual content. No implementation yet. Next gate: approve local retrieval tools and regression tests.

## Milestone 3 | 2026-12-12T20:33:03.4831793+05:30
ADR 002 implemented for retrieval. Read-only sources loaded into indexed in-memory SQLite, query-only after startup. Extra memory acceptable for this small dataset. Peer scopes opt-in, never fundable. Run python -B -m unittest discover -s code -v from root. Four tests passed covering 537 requests, 2110 client deliveries and case_01 metrics and budget reconstructed in test only. No model calls. Next: select compatible snapshots, distinguish partial, pending, unavailable and measured zero, test all three objectives. Agent integration, allocation, media, evaluator and submission still pending. Hard stop unconfirmed.

## Milestone 4 | 2026-12-12T20:51:06.9688066+05:30
ADR 003: Decimal calculations with unrounded limit checks. Select requested event and metric before latest visible snapshot. Signed seven-day requests require matching definition. Explicit pooling only, reject incompatible windows and definitions. Financial terms via structured columns, supplied question patterns or reservation records. Unseen wording requires review.
11 tests pass. All 270 worked primary and secondary metric entries match. All 2110 delivery diagnostics serialize. No scored ground truth verified. No model calls. Next: budget allocation with eligibility, scope/ad limits, fulfillment and booking rules. Remaining time depends on actual start.

## Milestone 5 | 2026-12-12T21:54:34.0578211+05:30
ADR 004: rank divisible placements by historical outcome or net contribution per dollar under constant returns and nested caps. Positive fulfillment capacity converted to spend at observed cost, rounded down to cents. Compare signed full bookings by projected whole outcomes or net value. Enumerate overlapping bundle alternatives and apply requested local and combined limits. No solver dependency.
18 tests passed, 37 sample allocations and balances matched, 500 scored budget checks passed. 46 provisional empty plans. 44 cases have creative gates. Review incomplete or conflicting pooled evidence in case_58 and case_161 at comparison milestone. Verify request-specific language and artwork before final runs. Still pending harness, media, comparisons, evaluator, reports, packaging. Remaining time unconfirmed.

## Milestone 6 | 2026-12-12T22:41:37.5205195+05:30
ADR 005: group comparisons by recorded comparison and arm, keep incompatible refill cohorts separate, and calculate prospective test feasibility after rollout. Prefer the largest feasible mutually exclusive slot. Test result dates use explicit request deadlines.
Verified 24 tests, 98 comparisons, 210 delivery assignments and 22 priced proposals including two sample requests. Corrected shared caps and gated two storefront requests. 48 provisional empty plans, 46 with creative gates. Next inspect actual served media and complete case-specific unpriced designs. No model calls.

## Milestone 7 | 2026-12-12T23:04:57.6147106+05:30
ADR 006: use reviewed asset annotations verified by SHA-256, with original timestamps filtered by delivery segment. Standard library runtime. See code/MEDIA.md. Use plan_rollout for integrated approvals. Local machine has about 32 GB RAM and 4 GB VRAM. Only a cloud Ollama entry was listed. No inference API used.
30 tests passed. Reviewed all 60 stills and sampled 28 videos. Audio levels checked, no transcription. Of 66 placement-sensitive requests, 63 funded. 30 comparison follow-ups and 21 peer or brief requests exercised including one sample. Benchmark eligibility still pending.
Five scored holds: 429 first-attempt rates 93% and 92% below 94%; 470 both contribution projections negative; 513 approved matcha has 8.91% cancellations above 8%; 639 conflicting Waluj footer with full image mandatory; 595 conservative hold on the same footer without explicit crop authorization.
Next milestone: integrate tools into the runtime, including benchmark checks, output assembly and local traces. Official hard stop remains unconfirmed.

## Milestone 8 | Recovered 2026-12-12T23:58:33.5427536+05:30
LangGraph 1.3.3 deterministic preview, 36 tests passed and 500 preview records verified against 3154 events. No LLM tool loop. Architecture change pending user agreement. See code/harness.py routing and next_step. Independent evaluator and final packaging pending.

## 2026-12-13T00:23:37.9536334+05:30 Live run readiness
LangChain create_agent with OpenAI first and Gemini fallback. Local preflight confirmed 500 IDs. Authentication, free access and inference pending. Live cases 0/500. Deadline unconfirmed.

2026-12-13T00:26:26.4026293+05:30 OpenAI model listing succeeded. Gemini credential missing. Free inference unconfirmed. Live progress 0/500.

2026-12-13T00:30:00.8577806+05:30 Decision per user request: OpenAI alone by default. Gemini opt-in via --with-gemini. Provider errors stop execution without fallback. Local initialization passed. Live 0/500 pending free access.

2026-12-13T00:47:08.8624570+05:30 Local Qwen3 4B pilot and Groq GPT-OSS 120B pilot use the same LangChain tools. Groq free plan token cap makes 500 cases uncertain. Groq key pending.

## 2026-12-13T01:04:04.2650681+05:30 Groq live pilot
Case_161 passed financial checks with GPT-OSS 120B. Six responses, five tool calls, 9555 tokens on the successful attempt alone. First attempt omitted required tools, second hit the rate limit. Clarified prompt and introduced 22-second pacing for Groq. See .runs/groq/case_161/trace.jsonl. Both arms spent the same amount. The generated claim about being cheaper overall needs correction through regeneration. No full run. At this usage 500 cases would require about 4.78M tokens, well above 200k daily.

2026-12-13T01:11:55.8733209+05:30 Backend audit: Groq pilot succeeded once. Local final attempt missed recorded_comparison, rollout and experiment. Bulk runner supports OpenAI and optional Gemini only. Evaluator, usage report, final CSV generation and reproducible submission path remain pending.

## ADR | 2026-12-13T01:32:36.1799058+05:30 | M10–M14 scored execution

The user approved Groq Free batch planning after the conversational pilot used 9,555 tokens for one request. OpenAI free inference was unconfirmed, the local Qwen pilot skipped mandatory tools and the fully conversational Groq loop would exceed the daily quota. The model selects supplemental tool calls per request in small groups. Python performs evidence checks, recovers omitted mandatory tools, authorizes funds and constructs cited answers. The model does not reconsider tool observations or write free-form rationales in this mode. The conversational pilot is retained separately.
 
M10 uses independent trace and numeric checks plus a shared-domain replay. M11 records tool recovery explicitly. M12 and M13 group the requests and preserve a resumable planning ledger with usage. M14 stages and verifies all rows before publishing. Tests passed for all 37 worked allocations, 270 metrics and 47 tests overall. Offline audit and scored publication results follow.

## 2026-12-13T01:35:39.8480530+05:30 M10–M14 verified
Groq GPT-OSS 120B produced 20 valid batches, 42,796 input and 16,542 output tokens, 59,338 total. Estimated free-plan cost USD 0. The scored API published 500 records and 500 verdicts. Offline replay reproduced the exact CSV SHA-256 3439be884bd3cfcdbf475e5c473ce3585e8b9b14f26570d245a09db2f62820c2. Read-only audit passed. 439 cases invoked at least one model-selected supplemental tool. In 57 cases evidence rules supplied missing calls. Counts can overlap.
495 PASS, 0 FAIL and 5 REVIEW for full holds. Cases 429 (routing threshold), 470 (negative contribution), 513 (creative and cancellation constraints), 595 and 639 (storefront conflicts). Preserve flags for review, especially the crop ambiguity in case 595. Shared rules may mask common errors.
M15 packaging, demo and interview pending. Official deadline unverified. About 13h20 remain if the first logged session start began the 20-hour window.

2026-12-13T01:42:58.7301022+05:30 Frontend discovery. Existing retrieval is case-bound. Proposed new question flow with explicit campaign scope, clarification and evidence checks. Awaiting architecture agreement.

## M15–M16 | 2026-12-13T02:10:42.8415521+05:30 | Pace browser workspace
Decision: Serve static HTML, CSS and JavaScript with a loopback-only Python API. Persist chat history and scenario overrides per conversation in browser IndexedDB. This avoids a shared chat database and keeps the existing SQLite evidence and output files read-only. Browser data is limited to one origin and profile. Local interpretation is the default and Groq Free is an optional intent parser, with tool execution and booking validation local in both modes. Template uploads support settled placement aggregates. Arbitrary files, new media, cross-campaign pooling and automatic ingestion of contractual terms are out of scope for the current workflow.
Validated 52 tests, all 500 supplied brief entry points and Chrome desktop/mobile workflows including upload errors, comparisons, chat isolation and reload. Optional Groq parsing checked using mocked responses only. Scored audit unchanged at 495 PASS and five REVIEW. Example interview flow: case_161, change budget to USD 300, limit to 11%, ask what changed, show sources, reset. Packaging and interview prep remain. About 12h45 of the initial 20h window remain if counted from the first logged session. Official deadline not verified.

## ADR | 2026-12-13T02:43:36.8986694+05:30 | Single autonomous chat agent
User requested removal of local and alternate chat modes. The browser now uses Groq GPT-OSS 120B via LangChain create_agent for every investigation. The question, scenario, up to three recent turns and selected tool results go to Groq. The backend validates explicit scenario edits and financial constraints. Required evidence checks allow one correction. Model failures are visible, with no canned answer. Live NDJSON streams middleware events, tool arguments, bounded outputs, timing, quota waits and validation. Complete conversations retain the public activity timeline. Historical chat entries have their original limited traces. Batch submission remains separate.
Live desktop and mobile Chrome verification covered Nike rollout and recorded_comparison, expanded results and reload. Synthetic CSV follow-up changed 5% to 10% and reallocated the USD 500 budget. 53 tests passed. Offline audit returned 495 PASS and five REVIEW with unchanged CSV hash. Free quotas, bounded 5400-character observations and generated prose remain limitations. About 12h12 remain on the estimated 20-hour session clock if measured from the initial transcript start.

2026-12-13T10:16:14.9641760+05:30 Campaign-facing UI. Plain-language activity and text reports replace technical labels and JSON in chat. Provider disclosures remain in data-use and upload dialogs. Technical traces remain in storage and the API. Live browser verification and 53 tests passed.

2026-12-13T10:20:52.2098156+05:30 Frontend proposal awaiting approval. See FRONTEND_PROPOSAL.md for wireframes, token palette, API boundaries and five reviewable increments. Approximately 4h34 remaining if the 20-hour clock started at the first log entry. Proposed 105 minutes of UI work, leaving about 2h49 for packaging, interview, rehearsal and contingencies. Official deadline unverified. No application changes.

2026-12-13T10:26:51.1501910+05:30 Rebrand proposal pending approval. ADGROVE_PALETTE.svg presents AdGrove with evergreen and lime as a candidate replacement for the earlier violet direction. No application changes.

## 2026-12-13T10:33:31.7124876+05:30 AdGrove identity approved and applied
Option A supersedes the violet Pace design. Evergreen navigation and lime actions highlight campaign workflows. Keep the legacy browser database identifier to retain history. Automatic dark mode. Chrome welcome checked at 1440, 1024 and 390 px. 53 tests passed, scored audit 495 PASS / 5 REVIEW. Live inference not repeated. Remaining proposal milestones separate.

2026-12-13T10:39:09.0567390+05:30 User requested Midnight Navy #09172F and Electric Blue #215FFF to replace evergreen and lime. Applied with lighter blue highlights for contrast. Chrome checked both themes at 390 and 1440 px.

## 2026-12-13T10:49:03.0508655+05:30 M17 and M18 ready for review
Decision: keep unsent drafts in memory per conversation to avoid persisting unsubmitted inputs. Refresh clears them. Display proposals separately using existing comparison fields to avoid double charging. Offline Chrome passed Nike, full hold, pending, priced proposal, download, draft switching and 390/768/1440 checks. No live inference. Pending M19 activity and recovery, M20 continuity/upload/accessibility, M21 regression and rehearsal.

## 2026-12-13T11:02:23.9878214+05:30 M19–M21 completed for review

- M19 decision. One active request per tab. AbortController stops reading, with an explicit retry to prevent accidental quota consumption. Background work may continue. Saved answers remain available as previews. Only a terminal answer is stored.
- M20 decision. IndexedDB retains completed conversations and uploads on the same browser origin. Send the last three exchanges plus settings. Keep drafts in memory. Offline history requires the page itself to load. CSV, keyboard, new-chat isolation and reload checked.
- M21. Chrome at 390/768/1440, fixture tests, 53 Python tests, one live Nike recommendation and report verified. Scored audit 495 PASS, 5 REVIEW. No live valid upload or live multi-turn run this pass. Remaining work includes investigating reviews, packaging and interview rehearsal. Deadline unconfirmed.

2026-12-13T11:17:10.8462086+05:30 Replaced horizontal comparison table with a container-responsive grid. Allocation stays beside the ad on compact cards. Verified 280–660 px in both themes and previous decision fixtures.

2026-12-13T11:23:31.3938943+05:30 Requirement audit. 53 tests passed, 495 PASS and 5 REVIEW. All 236 creative traces covered expected ads. Gap: case_37 still passes after one of two creative events removed in memory. Add per-ad completeness regression. Shared replay limits evaluator independence.

## 2026-12-13T11:42:19.5933133+05:30 M22 and local archive verification
- Decision. Use independent checks against dated source records before shared replay. Reuse structured checks with active chat scenarios. Restrict natural language checks to explicit contradictions. This avoids extra inference and preserves the free tier. Shared interpretation errors remain possible.
- Checked all five full holds in code/evaluation/hold_review.md. Retain 495 PASS, 5 REVIEW, 0 FAIL. No allocation changes.
- 61 Python tests, browser suite, two live template turns and clean archive replay succeeded. code.zip and output.csv verified. Regenerate the ZIP if implementation files change.
- Remaining: final trace collection after Codex closes per agent_trace_instructions.md, chat_transcript.zip and submission. No upload made. Estimated about 3h10 remaining assuming continuous time from first session. Official deadline unverified.

## M23-M29 interactive extensions and ADR

Use the browser catalog, local imports and drafts as campaign sources. Reset model memory and settings on switch. A new database or orchestration framework would add migration and replay risk. Keep hypothesis planning local to avoid transmitting briefs, with explicit consent for external visual analysis. User-reviewed observations can inform a test, never approve spending. USD scoring stays independent. The nominal INR adapter renders tool amounts after a live model overstated 400 as 400,000.
65 Python tests and Chrome regressions passed. Synthetic live still and MP4 checks exposed color and count errors. Synthetic headline and CTA read correctly. Corrected live INR template returned 400 booked and 100 remaining. No live research or advertising integrations. Remaining tasks include final archive verification, session trace export and submission.

2026-12-13T12:28:45.570847+05:30 Clean ZIP replay and audit verified. 500 rows and unchanged reports and traces. 495 PASS / 5 REVIEW / 0 FAIL. Estimated end 14:55 IST from original 20h window, official deadline unverified.

## 2026-12-13T12:40:09.698278+05:30 M30 scenario acceptance and ADR
Catalog matching uses supplied product descriptions. Structured intent classification is opt-in for unresolved requests to avoid sending private draft text automatically. Browser pilot weights preserve equal arms and reserve rounding. CPA limits gate uploaded placement caps. Sidebar uses real reports, saved proposals and existing intake. 66 Python tests, browser regression and clean 500-case archive audit passed. Public research deferred. Trace export and submission outstanding.

2026-12-13T12:45:39.103129+05:30 Sidebar search and scrolling verified. Refreshed ZIP replay identical.

2026-12-13T12:53:07.864565+05:30 M31 ADR. Separate preview database prevents mixing demonstration history with user chats. Sidebar seeded from saved decisions and labeled samples. Browser isolation tests, 66 Python tests and clean replay passed.

## 2026-12-13T13:11:19.169620+05:30 Shared campaign workspace

Campaign details, validated CSV mapping, optimizer scenarios, creative comparisons, experiment status, saved-run audit and exports are connected to the existing evidence and chat workflow. User workspace records remain browser-local. 68 Python tests, browser regressions, and 500-case clean replay passed.

2026-12-13T13:18:30.611780+05:30 Main workspace adds starter content once and preserves existing browser records. Verified with Chrome.

2026-12-13T13:23:17.789222+05:30 PDF is the default report export. The local renderer uses the saved analysis and no inference. Both downloads and a multipage INR document passed verification.

2026-12-13T13:39:23.607045+05:30 Unified sidebar scrolling and pinned New chat. Updated the AI review reminder. Browser checks passed and code.zip was refreshed.

2026-12-13T13:42:44.073898+05:30 Pinned the AdGrove logo and New chat together. Desktop and mobile browser checks passed.

2026-12-13T13:50:32.939964+05:30 Workspace collections use search and paging. Reports render a readable document preview and retain PDF download. Chrome checks and archive integrity passed.

2026-12-13T14:17:57.956015+05:30 Campaign and CSV analysis launches close their popup at handoff. Delayed-response browser regressions passed.

2026-12-13T14:39:19.585569+05:30 Critical requirement audit passed exact schema, replay, verdict and asset checks. Removing scored model selections with recovery left the 500 output rows identical. Scored model contribution is a known gap. Coding transcript archive pending session close.

2026-12-13T15:48:10.803347+05:30 Rationale focus pilot. Six scored cases, six PASS, six rationale changes, two selections differed from the first card. One Groq Free call used 2,533 tokens. Tampered evidence rejected. The published archive and output remain on the verified baseline.

2026-12-13T16:28:24.870059+05:30 Scored rationale focus exported. Model choices changed all 500 rationales and differed from the first card in 143 cases. 495 PASS, 5 REVIEW, 0 FAIL; non-rationale fields identical. Usage report includes both stages. Clean replay and live audit passed. Transcript helper staged, current session pending close.
