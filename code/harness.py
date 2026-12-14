"""Local, bounded tool orchestration. Each invocation owns one case's state."""
import json
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from allocation import current_limit, optimize
from benchmark import benchmark
from comparisons import analyze_comparisons
from creative import CreativeIndex, follow_up, opening_test, peer_idea, recommendations, review_placements
from designs import unpriced
from experiments import priced_proposal
from metrics import number


class State(TypedDict, total=False):
    case_id: str
    evidence: dict
    signals: dict
    approvals: list
    reviews: list
    plan: dict
    benchmark: dict
    comparisons: list
    creative: list
    proposal: dict
    row: dict
    warnings: list
    design_note: str
    verified: bool


def routing(req):
    q = req["question"].lower()
    reference = re.search(r"(delivery_\d+) as the reference", q)
    return dict(reference=reference[1] if reference else None,
                peers="peer" in q or "new still-image ad" in q or bool(reference),
                opening=any(x in q for x in ("opening-shot", "pickup-time selector", "opening of a later test")),
                follow_up="one follow-up a/b" in q)


def retrieve(state, store):
    key = state["case_id"]
    signals = routing(store.requests[key])
    evidence = store.retrieve(key, peers=signals["peers"])
    signals["completed"] = any(d["ab_tests"] for s in evidence["scopes"]
                               if s["case_id"] == key for d in s["deliveries"])
    return dict(evidence=evidence, signals=signals)


def inspect(state, index):
    approvals, reviews = review_placements(state["evidence"], index)
    return dict(approvals=sorted(approvals), reviews=reviews)


def allocate(state):
    plan = optimize(state["evidence"], creative_approvals=set(state["approvals"]))
    plan["creative_reviews"] = state["reviews"]
    return dict(plan=plan, creative=recommendations(plan))


def compare_reference(state, index):
    e, plan = state["evidence"], state["plan"]
    ref = state["signals"]["reference"]
    idea = peer_idea(e, plan, index)
    return dict(benchmark=benchmark(e, ref) if ref else {},
                creative=state["creative"] + ([idea] if idea else []))


def completed(state):
    return dict(comparisons=analyze_comparisons(state["evidence"], state["plan"]))


def design(state, index):
    e, plan, flags = state["evidence"], state["plan"], state["signals"]
    q = e["request"]["question"].lower()
    if flags["follow_up"]:
        proposal = follow_up(e, plan)
    elif flags["opening"]:
        proposal = opening_test(e, plan, index)
    else:
        proposal = priced_proposal(e, plan)
    creative = list(state["creative"])
    if flags["opening"] and proposal:
        creative.append(dict(ad_variant_id=proposal["base_ad_id"], element="opening shot",
                             proposed_change=proposal["arms"][1], reference=proposal["arms"][1],
                             source_id=proposal["source_id"]))
    note = None
    if not proposal:
        proposal, note = unpriced(e, plan, state.get("comparisons", []))
    warnings = []
    if not proposal and not note and any(t in q for t in ("a/b test", "follow-up test", "propose ", "testable sentence",
                                             "how would you test", "comparison if", "next test")):
        warnings.append("Review requested experiment. No automatic design selected.")
    if any(a["requires_media_review"] for a in state.get("comparisons", [])):
        warnings.append("Check the delivered creative before attributing effects.")
    if not plan["allocations"]:
        warnings.append("Review full hold and release conditions.")
    return dict(proposal=proposal or {}, creative=creative, warnings=warnings, design_note=note or "")


def assemble(state):
    """Build a preview with source details, keeping trace-only fields separate."""
    req, plan = state["evidence"]["request"], state["plan"]
    refs = {req["case_id"]: req["question"], req["campaign_id"]: req["success_event"]}
    catalog = {}
    for scope in state["evidence"]["scopes"]:
        catalog[scope["scope_id"]] = f"{scope['region']}, {scope['audience']}, {scope['channel']}, cap {scope['max_spend_usd']}"
        for limit in scope["limits"]:
            catalog[limit["limit_id"]] = limit["reason"]
        for d in scope["deliveries"]:
            catalog[d["ad_id"]] = d["ad_copy"] or d["brand"]
            catalog[d["delivery_id"]] = f"{d['ad_id']} on {d['delivery_date']}, spend USD {d['spend_usd']}"
            for r in d["outcome_reports"]:
                catalog[r["report_id"]] = f"{r['event']} count {r['count']} reported {r['reported_on']}"
            for r in d["secondary_reports"]:
                catalog[r["report_id"]] = f"{r['metric']} {r['numerator']}/{r['denominator']} reported {r['reported_on']}"
            for r in d["video_segment_metrics"]:
                catalog[r["segment_report_id"]] = f"{d['ad_id']} {r['segment_start_ms']}-{r['segment_end_ms']} ms, {r['cta_clicks']} CTA clicks"
            for r in d["ab_tests"]:
                catalog[r["comparison_id"]] = r["held_fixed"]

    def cite(*keys):
        for key in keys:
            if key and key not in refs:
                refs[key] = catalog[key]

    def cite_metric(m):
        cite(m["ad_variant_id"], m["scope"]["scope_id"], *m["delivery_ids"],
             *m["report_ids"], m.get("finance_source_id"))

    metrics, reasons = [], []
    for check in plan.get("checks", []):
        cite(check["scope_id"], check.get("limit_id"))
        if "metric" in check:
            m = check["metric"]
            metrics.append(m)
            cite_metric(m)
            if check["reason"] == "Funded":
                p, s = m["primary"], m["secondary"]
                rate = s["value"] if s["value"] is not None else "pending"
                market = next(sc["region"] for sc in state["evidence"]["scopes"]
                              if sc["scope_id"] == check["scope_id"])
                amount = next(a["allocation_usd"] for a in plan["allocations"]
                              if (a["scope"]["scope_id"], a["ad_variant_id"]) ==
                              (check["scope_id"], check["ad_id"]))
                reasons.append(f"Book USD {amount:.2f} for {check['ad_id']} in {market}. "
                               f"Its {p['status']} {p['name'].replace('_',' ')} is {p['value']} {p['unit']} "
                               f"and {s['name'].replace('_',' ')} is {rate}{'%' if rate != 'pending' else ''} "
                               f"(limit {s['operator']} {s['limit']}%).")
                if "audit_bounds" in m:
                    reasons.append(f"Worst-case audit rate {m['audit_bounds']['worst_pct']}%.")
        if not plan["allocations"]:
            reason = check["reason"]
            if "metric" in check:
                metric = check["metric"]
                sec, primary = metric["secondary"], metric["primary"]
                if reason == "Secondary audit failed or unresolved" and sec["meets_limit"] is False:
                    reason = (f"{sec['name'].replace('_', ' ')} was {sec['value']}% "
                              f"against the required {sec['operator']} {sec['limit']}%")
                elif reason == "No supported positive return" and primary["name"] == "net_value":
                    reason = f"{primary['status']} net value is USD {primary['value']}"
            reasons.append(f"Hold {check['ad_id']} in {check['scope_id']}. {reason}.")
    if not plan["allocations"]:
        causes = {c["reason"] for c in plan.get("checks", [])}
        if "Creative approval required" in causes:
            reasons.append("Require a placement-cleared asset before release.")
        if "Secondary audit failed or unresolved" in causes:
            reasons.append("Reconsider after a closed audit passes all required checks.")
        if "No supported positive return" in causes:
            reasons.append("Reconsider only with evidence of positive net return.")
    if "projections" in plan:
        cite(*plan["limit_ids"])
        total_n = sum(line["uninstalls"] for line in plan["projections"])
        total_d = sum(line["installs"] for line in plan["projections"])
        combined = 100 * total_n / total_d if total_d else None
        local = re.search(r"(\d+)% uninstall cap in every funded market", req["question"])
        for line in plan["projections"]:
            cite(line["scope_id"], line["ad_variant_id"])
            n, d = (line["uninstalls"], line["installs"]) if local else (total_n, total_d)
            limit = float(local[1] if local else req["secondary_limit_pct"])
            rate = 100 * n / d
            metrics.append(dict(ad_variant_id=line["ad_variant_id"], scope={"scope_id": line["scope_id"]},
                market_projection=line,
                primary=dict(name=req["objective"], unit="count", value=line["orders"], status="projected"),
                secondary=dict(name=req["secondary_metric"], unit="percent", value=round(rate, 2),
                    aggregation="market" if local else "rollout", numerator=n, denominator=d, status="projected",
                    operator=req["secondary_operator"], limit=limit, meets_limit=rate <= limit)))
        reasons.append(f"Fixed options support {plan['projected_outcomes']} projected outcomes.")
        if combined is not None:
            reasons.append(f"Rollout uninstalls {total_n}/{total_d} ({combined:.2f}%) "
                           f"against the {req['secondary_limit_pct']}% ceiling.")
    for item in state["creative"]:
        cite(item.get("source_id"), *item.get("source_ids", []))
    comparisons = list(state.get("comparisons", []))
    for test in comparisons:
        cite(test["comparison_id"])
        for arm in test["arm_metrics"].values():
            for metric in arm:
                cite_metric(metric)
    proposal = state["proposal"]
    if proposal:
        comparisons.append(proposal)
        cite(proposal.get("source_id"), proposal.get("quote_source_id"), proposal.get("requirement_source"))
        for segment in proposal.get("engagement", []):
            cite(segment["source_id"])
    if state.get("benchmark"):
        b = state["benchmark"]
        reasons.append(b["reason"])
        for name in ("reference", "baseline"):
            data = b[name]
            if data:
                cite(data["report_id"], data["delivery_id"], data["denominator_id"])
                reasons.append(f"{name.capitalize()} {data['event']} {data['numerator']}/{data['denominator']} "
                               f"({data['rate_pct']}%). {data['definition']}")
    if state.get("design_note"):
        reasons.append(state["design_note"])
    for test in state.get("comparisons", []):
        for arm in test["arm_metrics"].values():
            for m in arm:
                if m["primary"]["status"] == "pending":
                    reasons.append(f"Wait for verified outcomes for {m['ad_variant_id']}.")
                elif m["secondary"]["meets_limit"] is False:
                    reasons.append(f"{m['ad_variant_id']} fails the tested limit at {m['secondary']['value']}%.")
    reasons.append(f"USD {plan['unallocated_budget_usd']:.2f} remains after rollout.")
    return dict(row=dict(case_id=req["case_id"], allocations_json=plan["allocations"],
                         unallocated_budget_usd=plan["unallocated_budget_usd"],
                         decision_metrics_json=metrics, creative_recommendations_json=state["creative"],
                         comparisons_json=comparisons,
                         evidence_refs_json=[dict(source_id=k, detail=v) for k, v in refs.items()],
                         rationale=" ".join(reasons)))


def validate(state):
    row, evidence = state["row"], state["evidence"]
    req = evidence["request"]
    if row["case_id"] != req["case_id"]:
        raise ValueError("Case mismatch")
    scopes = {s["scope_id"]: s for s in evidence["scopes"] if s["fundable_scope"]}
    totals, seen = {}, set()
    for line in row["allocations_json"]:
        sid, ad = line["scope"]["scope_id"], line["ad_variant_id"]
        amount = number(line["allocation_usd"])
        if sid not in scopes or amount <= 0 or (sid, ad) in seen:
            raise ValueError("Invalid, duplicate or ineligible placement")
        if not any(d["ad_id"] == ad and d["ad_source"] == "campaign" for d in scopes[sid]["deliveries"]):
            raise ValueError("Unrecognized ad")
        limit = current_limit(scopes[sid], ad, req["as_of"])
        if limit and (amount > number(limit["max_spend_usd"]) or limit["remaining_capacity"] == 0):
            raise ValueError("Ad limit exceeded")
        if state["plan"].get("checks"):
            check = next((c for c in state["plan"]["checks"]
                          if (c["scope_id"], c["ad_id"]) == (sid, ad)), None)
            if not check or check["reason"] != "Funded" or amount > number(check["cap_usd"]):
                raise ValueError("No cleared candidate for allocation")
        seen.add((sid, ad))
        totals[sid] = totals.get(sid, 0) + amount
        cap = scopes[sid]["max_spend_usd"]
        if cap is not None and totals[sid] > number(cap):
            raise ValueError("Scope overspend")
    balance = number(row["unallocated_budget_usd"])
    if balance < 0 or sum(totals.values()) + balance != number(req["budget_usd"]):
        raise ValueError("Budget mismatch")
    for column, value in row.items():
        if column.endswith("_json") and (not isinstance(value, list) or
                                        any(not isinstance(item, dict) for item in value)):
            raise ValueError(f"{column} must be an array of objects")
    for test in row["comparisons_json"]:
        if "available_for_test_usd" in test and number(test["available_for_test_usd"]) != balance:
            raise ValueError("Test funds must equal the rollout balance")
    json.dumps(row, allow_nan=False)
    return dict(verified=True)


def explanation(node, state):
    signals = state["signals"]
    plan = state.get("plan", {})
    if node == "retrieve":
        return f"Cutoff {state['evidence']['request']['as_of']}. Route signals {signals}"
    if node == "inspect":
        return f"Checked placement rules. {len(state['reviews'])} creative reviews."
    if node == "allocate":
        return f"Applied eligibility and spending constraints. {len(plan['allocations'])} bookings."
    if node == "reference":
        return state["benchmark"].get("reason", "Peer creative requested.")
    if node == "completed":
        return f"Found {len(state['comparisons'])} recorded experiments by cutoff."
    if node == "design":
        return state["design_note"] or ("Proposed a controlled test." if state["proposal"] else "No test selected.")
    if node == "assemble":
        return f"Built eight output fields with {len(state['row']['evidence_refs_json'])} source references."
    return "Checked eligible placements, ad and scope caps, budget, test funds and JSON fields."


class CampaignHarness:
    def __init__(self, store):
        self.store = store
        index = CreativeIndex(store.root)
        graph = StateGraph(State)
        graph.add_node("retrieve", lambda state: retrieve(state, store))
        graph.add_node("inspect", lambda state: inspect(state, index))
        graph.add_node("allocate", allocate)
        graph.add_node("reference", lambda state: compare_reference(state, index))
        graph.add_node("completed", completed)
        graph.add_node("design", lambda state: design(state, index))
        graph.add_node("assemble", assemble)
        graph.add_node("validate", validate)
        graph.add_edge(START, "retrieve")
        graph.add_edge("retrieve", "inspect")
        graph.add_edge("inspect", "allocate")

        def next_step(state):
            if state["signals"]["peers"] and "benchmark" not in state:
                return "reference"
            return "completed" if state["signals"]["completed"] else "design"

        graph.add_conditional_edges("allocate", next_step, ["reference", "completed", "design"])
        graph.add_conditional_edges("reference", next_step, ["completed", "design"])
        graph.add_edge("completed", "design")
        graph.add_edge("design", "assemble")
        graph.add_edge("assemble", "validate")
        graph.add_edge("validate", END)
        self.graph = graph.compile()

    def run(self, case_id, *, trace=None):
        state = {"case_id": case_id}
        for update in self.graph.stream(state, stream_mode="updates"):
            for node, changes in update.items():
                state.update(changes)
                if trace:
                    trace(dict(case_id=case_id, step=node, reason=explanation(node, state), output=changes))
        if not state.get("verified"):
            raise RuntimeError("Workflow did not finish validation")
        return state
