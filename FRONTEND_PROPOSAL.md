# AdGrove | Frontend proposal for approval

**Status** AdGrove identity approved and applied 13 December 2026. Remaining milestones proposed. The working demo stays available at [AdGrove](http://127.0.0.1:8765).

## 1. Who uses AdGrove and what they need

A campaign manager wants to choose the next placement, see what the client can afford, and explain why an apparently better ad may be disqualified. An analyst needs the reporting date, qualifying outcome, audience, limits and records behind that choice. A judge can play either role and change a constraint during the demo.

The [problem statement](problem_statement.md) calls for an agent and evaluator. It asks whether evidence was eligible at the cutoff, whether calculations and comparisons support the claims, and whether the plan respects objectives, eligibility and limits. No separate numerical UI weight is specified in the repository. Each visible feature should help users check one of these things.

| Capability observed in the checkout | Status and consequence |
|---|---|
| 500 briefs for 30 campaigns, uploaded aggregate CSVs, scenario edits, source records, saved conversations and text report export | Available. Preserve these flows and the current IndexedDB records. |
| One LangChain agent with seven tools | Available. It can consult the brief, metrics, creative details, allocation, recorded comparisons, peer benchmarks and experiment design. Python handles eligibility, calculations and budget checks. |
| Memory and new questions | Partial. History is stored per browser and origin. The live model receives at most three recent turns, with each history field clipped to 320 characters, plus the active scenario. Questions remain scoped to one brief or uploaded dataset. |
| Live activity | Partial. Real steps include starts, finishes, failures, wait events and elapsed milliseconds. One complete answer follows. No streamed answer tokens, complete future plan, approval queue or delegation. |
| Evaluation | The existing scored report has 495 passes and 5 reviews. This is a separate batch workflow. A new chat has financial checks, not the scored evaluator's verdict. |
| Public access | The server binds to loopback. There is no account, authentication, shared session, background job registry or multi-user access control. |

## 2. Product direction

Keep the AdGrove identity and make a clear decision the focus of each reply. Show **what to fund, where, how much, and what could change the choice**. Keep conversation and comparisons visible together. Use the right panel for persistent constraints. Show the work inside the turn that produced it so an older investigation remains paired with its answer.

Use a short, visible label for a hypothetical scenario. A proposed test gets a separate card with its cost, timing and decision rule when supplied. It never reduces today's rollout balance. If the recommendation is a hold, explain the failed condition, the unallocated amount and the evidence needed to reconsider. Display a pending metric as “Pending” and a measured zero as 0.

## 3. Design tokens

AdGrove pairs midnight navy #09172F navigation with electric blue #215FFF actions and white #FFFFFF labels. The light canvas #F5F8FF and white cards keep evidence readable. Success #00664E, warning #A44914, error #B32B42 and information #1D5796 distinguish outcomes. See code/web/style.css for all tokens and automatic dark mode.

- Segoe UI and system sans-serif. Welcome 32/40, decision 22/30, body 16/25, control 14/20, caption 13/18. Use tabular figures for money and rates. Preserve user-supplied identifiers.
- Spacing scale 4, 8, 12, 16, 24, 32, 48 px. Corners 8 px for controls, 14 px for cards, 18 px for composer and dialogs. Only raised surfaces get a soft shadow, 0 4px 16px #1A20320D.
- Existing line icons at 18–20 px. Aim for 44 px touch targets. Hover uses the accent surface. Current selection adds a marker and accessible selected state. Focus uses a 3 px primary outline with offset. Disabled controls show a reason. Honor reduced motion.
- Default to light for the demo. If both themes pass contrast and browser checks, follow system appearance and offer a remembered override in About AdGrove.

## 4. Navigation and priorities

Priority means value for this demo. The required submission artifacts remain unchanged.

| Priority | Surface | Purpose and demo value | Current support | Effort |
|---|---|---|---|---|
| Must | New chat | Start an isolated investigation, preserving a typed draft during brief selection. High value for first use. | Existing browser state and catalog | Low |
| Must | Campaigns | Search briefs by brand, market, question or ID. Show date, budget and eligible regions before sending. High value for preventing scope mistakes. | Catalog and IndexedDB | Low |
| Must | Upload campaign | Start from new evidence. Template, validation and repairable row errors show generalization. | Template and ask API, existing form | Medium |
| Must | Recent chats | Resume, search and delete conversations. Show scenario continuity across refresh. | IndexedDB | Low |
| Must | Inline activity and sources | Reveal real checks, relevant records, failed requirements and retries. High value for explaining decisions. | Step events, answer, existing references | Medium |
| Must | Campaign context | Verify market, budget, date and metric limit while changing assumptions. | Answer and catalog, with some fields only after response | Low |
| Should | Report actions | Copy or save the decision, evidence and separate test proposal from the relevant answer. | Existing text download, structured comparisons | Low |
| Should | About AdGrove and help | Explain supported questions, privacy, storage and upload limits before sharing. | Existing dialog and browser preferences | Low |
| Good to have | Appearance and recent reports | Optional dark theme and a filter for chats with saved answers. | Browser-side only | Medium |
| Future | Separate workspace, agent catalog, task center, files, integrations, approvals, full settings and artifact library | Useful for teams or multiple agents. No separate services or lifecycle to manage today. | New backend and authorization needed | High |

No mode selector. Keep raw tool names, tokens, model identifiers and JSON out of ordinary chat. Explain the external processor in data-use information and before imports. There is no separate developer page in this scope.

## 5. Proposed wireframes

### First visit

~~~text
┌────────────────┬────────────────────────────────────────────────────┐
│ AdGrove           │ New chat                                           │
│ + New chat     │                                                    │
│ Campaigns      │    Where should your next campaign dollar go?       │
│ Upload CSV     │    Compare ads against your goal and limits.        │
│                │                                                    │
│ Recent chats   │    [Try Nike · California]  [Browse briefs]         │
│ Search         │    [Analyze a campaign CSV]                         │
│                │                                                    │
│                │    ┌ Ask a campaign question…                    ┐  │
│ About AdGrove     │    └ [+] [Choose campaign]               [Send] ┘  │
└────────────────┴────────────────────────────────────────────────────┘
~~~

No request runs on first load. With a draft but no campaign, Send opens the picker. Selecting a campaign preserves the draft and shows the applicable brief before submission.

### Campaign conversation and optional evidence

~~~text
┌───────────────┬───────────────────────────────────────┬──────────────────┐
│ + New chat    │ Nike / California           [Context] │ Campaign context │
│ Campaigns     │                    Which ad and why? │ Air Monarch IV   │
│ Upload CSV    │ AdGrove                                  │ California       │
│               │ ▸ How AdGrove reached this decision      │ Sep 26, 2026     │
│ Recent chats  │ Fund Ad 92 in California · $125       │                  │
│ Nike · CA     │ Ad 173 costs less per retained order  │ Budget $125      │
│               │ but exceeds the 10% return limit.     │ Remaining $0     │
│               │                                       │                  │
│               │ Ad     Cost/order    Returns   Booked │ Goal             │
│               │ 92       $9.83       9.35% ✓    $125 │ Cost per order   │
│               │ 173      $5.65      10.46% !    Hold │ Returns ≤ 10%    │
│               │ [Sources] [Copy] [Save report]        │                  │
│               │ [What if the limit is 11%?]           │ [Original brief] │
│ About AdGrove    │ [+] [Nike] Ask a follow-up…    [↑]   │ [Reset]          │
└───────────────┴───────────────────────────────────────┴──────────────────┘
~~~

The example uses recorded case_161 values. In a live run, show only checks that have started. Expand each for factual results and observed duration. The following is a layout example, not a promised order.

~~~text
▾ Checking the recommendation                         [Collapse]
  ✓ Calculated the budget split                       [Details]
  ◌ Comparing recorded results
  [Stop waiting]
~~~

### Import and mobile

~~~text
┌ Upload campaign ──────────────────────────── [×] ┐
│ [Download template]   What data will be shared? │
│ Name                         Budget (USD)       │
│ Outcome                      Goal               │
│ Secondary metric             Direction  Limit   │
│ [Choose CSV]                 [Analyze campaign] │
│ Row-specific errors stay beside the form.       │
└──────────────────────────────────────────────────┘

┌ ☰   Nike · California     [Context] ┐
│ Question                            │
│ ▸ Analysis details                  │
│ Fund Ad 92 · $125                   │
│ Ad 92     $9.83/order  9.35%  Pass  │
│ Ad 173    $5.65/order 10.46%  Hold  │
│ [Sources] [Save]                    │
│ [Ask a follow-up…]             [↑]  │
└─────────────────────────────────────┘
~~~

Above 1150 px, use a 232 px navigation rail, a readable chat column and an optional 288 px context panel. On tablets context becomes a drawer. Below 740 px both side panels become separate drawers. Keep one open at a time, trap focus while modal and return focus on close. Stack complex rows or allow labeled table scrolling. Keep the composer above the mobile keyboard.

## 6. User journey and demonstration

1. Start with the Nike California example. Ask “Which ad should we fund, and why?” Explain the client wants retained orders subject to the return ceiling.
2. Open live activity and the recorded comparison. Show the equal historical spend, 65 versus 113 qualifying outcomes, and the return limit that blocks Ad 173.
3. Ask “What if the return limit is 11%?” Show the changed assumption beside the new allocation. The original brief and submission remain intact.
4. Ask “What changed?” Open a source, then save the recommendation. Demonstrate that the UI distinguishes a historical comparison from a future test.
5. If time permits, upload the sample CSV and change its limit from 5% to 10%. If the provider is unavailable, explicitly show a previously saved conversation as history. Never label an old run as live.

## 7. Components and integration

~~~text
App shell
├── Navigation · chat search · history · About
├── Conversation
│   ├── Welcome · brief picker · upload dialog
│   ├── Turn
│   │   ├── Question · scenario changes
│   │   ├── Activity disclosure · step detail · retry
│   │   ├── Decision · allocation table · hold reason · test proposal
│   │   └── Sources drawer · copy · report
│   └── Suggested questions · composer · connection status
└── Campaign context · original brief · reset
~~~

Preserve the single-page HTML/CSS/JavaScript application. Use the existing app.js entry point, group functions by feature, isolate stream parsing from rendering and use style.css tokens. No framework migration, new package, client router or auth service. The Python server currently serves a fixed allowlist. New module files would require explicit server routes. Keep one page and browser dialogs for this iteration.

| Interface | Real behavior and intended use |
|---|---|
| GET /api/catalog | Existing brief metadata and key presence. Key presence cannot establish provider availability. Keep saved chats accessible if the catalog is offline. |
| GET /template.csv and GET /media/… | Serve the upload example and approved JPEGs. No general video endpoint. |
| POST /api/ask | JSON with id, message, settings, recent history and optional upload. The body is limited to 350,000 bytes. The CSV UI limit is 300 KB and 200 rows. |
| Response stream | Fetch reads newline-delimited JSON, one complete object per line. Buffer split chunks. Update each step by its turn and step ID. Only an answer event completes the turn. HTTP 200 can contain an error event. |
| Conversation store | IndexedDB stores completed chats and inputs. Maintain in-memory drafts and a request ID per active turn. Preserve the existing data shape. Escaped text, safe emphasis and structured tables suffice. Avoid untrusted HTML and unnecessary code renderers. |

Long requests should allow reading history and evidence without a second submission. Update only the originating conversation. Preserve draft and completed checks on errors. Stop waiting can abort the browser reader and ignore late events. It cannot retroactively cancel an API call or guarantee quota recovery. Do not claim server-side cancellation. No auto-retry on interrupted streams. The backend already handles bounded quota retries and one evidence correction.

## 8. Delivery, verification and interview checkpoints

Each milestone produces a short walkthrough of the change, problem solved, state or event flow, integration, trade-off, test result and interview question. Stop at the agreed review points.

| Time | Increment | Verification and interview prompt |
|---|---|---|
| 0–20 min | Tokens, navigation and welcome | Check keyboard focus, draft retention, touch targets and no auto-run. Why keep the current stack? |
| 20–50 min | Decision, constraint comparison, evidence and separate test view | Check Nike, an unfunded plan, a pending value and a priced test. How do you avoid double-counting a proposed test? |
| 50–75 min | Activity, elapsed time, interruption and recovery | Exercise split events, a quota wait, retry, disconnect and late events. Why can a successful HTTP response still fail? |
| 75–90 min | Memory, upload, accessibility and responsive checks | Reload, switch chats, test invalid uploads and browser widths 390, 768 and 1440. What does the model remember versus the browser? |
| 90–105 min | Regression, audit and rehearsal | Run offline tests, scored audit, one live smoke test if quota permits, and verify the downloadable report. Why does the batch verdict not validate new chat turns? |

Review after the decision view and before final handoff. Estimated 4h35 remaining at the repository clock check assuming a continuous 20-hour window from the first session entry. This is not an official deadline. Reserve about 2h50 for packaging, rehearsal, interview and buffer. If less time remains, defer themes, richer formatting and concurrency first. Keep verified evidence, trustworthy activity and export intact.
