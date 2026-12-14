"""Check decision traces and outputs using the original evidence, without model calls."""
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from math import ceil
import re

from harness import CampaignHarness
from metrics import calculate_metrics
from creative import CreativeIndex, describe
from rationale_focus import focused_rationale


def money(value):
    return Decimal(str(value))


def placement(item):
    return item["scope"]["scope_id"], item["ad_variant_id"]


def check_answer(answer, evidence, rollout):
    """Reject explicit contradictions in live prose. This checks a bounded set of claim forms."""
    text = answer.replace("**", "").replace("`", "")
    ads = {d["ad_id"] for sc in evidence["scopes"] for d in sc["deliveries"]}
    funded = {a["ad_variant_id"] for a in rollout["bookings"]}
    if evidence["request"]["case_id"] != "custom" and set(re.findall(r"\bad_\d+\b", text)) - ads:
        return "The answer references an ad outside the campaign evidence."
    amounts = defaultdict(Decimal)
    for a in rollout["bookings"]:
        amounts[a["ad_variant_id"]] += money(a["allocation_usd"])
    for match in re.finditer(
            r"(?:^|[.!?]\s+)(?:I recommend (?:that you )?)?(?:fund|allocate|book|spend)\s+"
            r"(?:(?:USD\s*|\$)([\d,]+(?:\.\d+)?)\s+(?:to|for|on)\s+)?([\w-]+)", text, re.I):
        value, ad = match.groups()
        if ad in ads and (ad not in funded or (value and money(value.replace(",", "")) != amounts[ad])):
            return "The recommendation disagrees with the authorized bookings."
    for value in re.findall(r"(?:USD\s*|\$)([\d,]+(?:\.\d+)?)\s+(?:left|unspent|unallocated|remaining)\b", text, re.I):
        if money(value.replace(",", "")) != money(rollout["remaining_usd"]):
            return "The unallocated amount differs from the budget calculation."
    return None


def check_quote(test, balance, errors):
    for option in test.get("slot_options", []):
        check_quote(option, balance, errors)
    if "estimated_cost_usd" not in test:
        return
    cost = money(test["estimated_cost_usd"])
    if money(test["available_for_test_usd"]) != balance or test["fits_budget"] != (cost <= balance):
        errors.append("Test funding disagrees with the post-rollout balance")
    if "media_per_arm_usd" in test and cost != 2*money(test["media_per_arm_usd"]) + money(test["setup_usd"]):
        errors.append("Incorrect test price")
    if "start_date" in test:
        days = ceil(test["required_per_arm"] / test["daily_per_arm"]) + test["review_days"]
        result = date.fromisoformat(test["start_date"]) + timedelta(days=days)
        if result.isoformat() != test["result_date"] or ("result_deadline" in test and
                test["fits_deadline"] != (result.isoformat() <= test["result_deadline"])):
            errors.append("Test timing mismatch")
    if test["feasible"] != all(v for k, v in test.items() if k.startswith("fits_")):
        errors.append("Test feasibility mismatch")


def check_metric(metric, req, deliveries, refs, errors):
    p, s = metric["primary"], metric["secondary"]
    limit = req["secondary_limit_pct"]
    if "market_projection" in metric:
        local = re.search(r"(\d+(?:\.\d+)?)% uninstall cap in every funded market", req["question"])
        if local:
            limit = local[1]
    if s["operator"] != req["secondary_operator"] or money(s["limit"]) != money(limit):
        errors.append("Secondary constraint differs from client instruction")
    if p["name"] != req["objective"] or s["name"] != req["secondary_metric"]:
        errors.append("Wrong objective or secondary metric")
    if s["status"] in ("confirmed", "projected") and s["denominator"]:
        num = 100 * money(s["numerator"])
        den = money(s["denominator"])
        threshold = money(s["limit"]) * den
        passed = num <= threshold if s["operator"] == "<=" else num >= threshold
        if passed != s["meets_limit"] or abs(num/den - money(s["value"])) > Decimal("0.00501"):
            errors.append("Secondary rate or limit check mismatch")
    if "market_projection" in metric:
        return
    rows = [deliveries[d] for d in metric["delivery_ids"]]
    if not set(metric["delivery_ids"] + metric["report_ids"]) <= refs:
        errors.append("Missing delivery or report citation")
    if any((d["scope_id"], d["ad_id"]) != placement(metric) for d in rows):
        errors.append("Incompatible placement pooled")
    if len(rows) != len(set(metric["delivery_ids"])) or any(d["delivery_date"] > req["as_of"] for d in rows):
        errors.append("Repeated or future delivery")
    spend = sum(money(d["spend_usd"]) for d in rows)
    if spend != money(metric["spend_usd"]):
        errors.append("Spend mismatch")
    if s["status"] == "confirmed":
        audits = [r for d in rows for r in d["secondary_reports"] if r["metric"] == req["secondary_metric"]
                  and r["report_id"] in metric["report_ids"]]
        if (len(audits) != len(rows) or {r["delivery_id"] for r in audits} != set(metric["delivery_ids"])
                or any(max(r["reported_on"], r["settles_on"] or "") > req["as_of"] for r in audits)
                or any(sum(a[k] for a in audits) != s[k] for k in ("numerator", "denominator"))):
            errors.append("Secondary counts or settlement mismatch")
    if p["status"] not in ("confirmed", "projected"):
        return
    reports = [r for d in rows for r in d["outcome_reports"] if r["report_id"] in metric["report_ids"]
               and r["event"] == req["success_event"] and r["stage"] == "outcome"]
    if (len(reports) != len(rows) or {r["delivery_id"] for r in reports} != set(metric["delivery_ids"])
            or any(max(r["reported_on"], r["settles_on"] or "") > req["as_of"] for r in reports)):
        errors.append("Missing or unsettled outcome")
        return
    n = sum(r["count"] for r in reports)
    if n != metric["qualifying_outcomes"]:
        errors.append("Qualifying count mismatch")
    if p["name"] == "cost_per_outcome":
        expected = spend / n
    elif p["name"] == "net_value":
        expected = (metric.get("projected_outcomes", n) * (money(metric["unit_contribution_usd"])
                    - money(req["incentive_cost_usd"] or 0)) - money(metric.get("reservation_usd", spend)))
    else:
        expected = n
    if abs(expected - money(p["value"])) > Decimal("0.00501"):
        errors.append("Primary arithmetic mismatch")


def check_creative(items, deliveries, refs, index, errors):
    """Resolve each creative citation back to its served copy, asset and time window."""
    for item in items:
        ids = set(item.get("source_ids", []))
        if item.get("source_id"):
            ids.add(item["source_id"])
        if not ids or not ids <= refs:
            errors.append("Uncited creative claim")
        if "source_id" in item:
            matches = [d for d in deliveries.values() if d["ad_id"] == item["ad_variant_id"]
                       and any(seg["segment_report_id"] in ids for seg in d["video_segment_metrics"])]
            if not any(f["detail"] in item["reference"] and f["source_id"] in ids
                       for d in matches for f in index.inspect(d)["facts"]):
                errors.append("Unsupported video observation")
            continue
        # A peer supplies inspiration. A separate client delivery can supply the benchmark.
        matches = [deliveries[k] for k in ids if k in deliveries and
                   (item["ad_variant_id"] is not None or deliveries[k]["ad_source"] == "peer")]
        if len(matches) != 1:
            errors.append("Creative claim lacks a unique delivery")
            continue
        d = matches[0]
        if d["ad_id"] not in ids or ("scope" in item and placement(item) != (d["scope_id"], d["ad_id"])):
            errors.append("Creative source belongs to another placement")
        if "reference_delivery_id" in item:
            reference = deliveries.get(item["reference_delivery_id"])
            if not reference or item["reference_ad_source"] != reference["ad_source"]:
                errors.append("Invalid performance reference")
        if item["reference"] != describe(index.inspect(d)):
            errors.append("Creative claim differs from cited asset")


def check_decision(evidence, row, errors, index):
    """Check the actual scenario without calling the planner, optimizer or comparison generator."""
    req = evidence["request"]
    key = req["case_id"]
    scopes = {s["scope_id"]: s for s in evidence["scopes"]}
    deliveries = {d["delivery_id"]: d for sc in scopes.values() for d in sc["deliveries"]}
    if row["case_id"] != key:
        errors.append("Wrong request")
    arms = defaultdict(lambda: defaultdict(set))
    for did, d in deliveries.items():
        if scopes[d["scope_id"]]["case_id"] != key:
            continue
        for record in d["ab_tests"]:
            if record["reported_on"] <= req["as_of"]:
                arms[record["comparison_id"]][record["arm_id"]].add(did)
    reported = [t["comparison_id"] for t in row["comparisons_json"] if t["status"] == "analyzed"]
    if sorted(reported) != sorted(arms):
        errors.append("Missing, duplicate or unrelated comparison")
    booked = set()
    refs = {item["source_id"] for item in row["evidence_refs_json"]}
    check_creative(row["creative_recommendations_json"], deliveries, refs, index, errors)
    metrics = {placement(m): m for m in row["decision_metrics_json"]}
    for m in row["decision_metrics_json"]:
        check_metric(m, req, deliveries, refs, errors)
    balance = money(row["unallocated_budget_usd"])
    funded = defaultdict(Decimal)
    for a in row["allocations_json"]:
        sid, ad = placement(a)
        if (sid, ad) in booked:
            errors.append("Duplicate allocation")
        booked.add((sid, ad))
        if not scopes[sid]["fundable_scope"] or not any(
                d["ad_id"] == ad and d["ad_source"] == "campaign" for d in scopes[sid]["deliveries"]):
            errors.append("Booking outside campaign scope")
        amount = money(a["allocation_usd"])
        funded[sid] += amount
        sc = scopes[sid]
        limits = [r for r in sc["limits"] if r["ad_id"] == ad and
                  max(r["effective_on"], r["reported_on"]) <= req["as_of"]]
        if limits:
            latest = max(limits, key=lambda r: (r["effective_on"], r["reported_on"]))
            if amount > money(latest["max_spend_usd"]) or latest["remaining_capacity"] == 0:
                errors.append("Ad capacity or cap exceeded")
        if (not sc["eligible"] or sc["case_id"] != key or amount <= 0 or
                (sc["max_spend_usd"] is not None and funded[sid] > money(sc["max_spend_usd"]))):
            errors.append("Ineligible booking or scope cap exceeded")
        metric = metrics[(sid, ad)]
        if metric["secondary"]["meets_limit"] is not True and not (
                req["secondary_operator"] == "<=" and "audit_bounds" in metric and
                metric["audit_bounds"]["worst_pct"] <= float(req["secondary_limit_pct"])):
            errors.append("Funded secondary check failed")
    projected = [m for m in row["decision_metrics_json"] if "market_projection" in m]
    if projected:
        lines = [m["market_projection"] for m in projected]
        if {placement(m) for m in projected} != booked or len(projected) != len(booked):
            errors.append("Projection coverage differs from bookings")
        n = sum(line["uninstalls"] for line in lines)
        d = sum(line["installs"] for line in lines)
        if d <= 0 or 100*n > money(req["secondary_limit_pct"])*d:
            errors.append("Combined uninstall limit exceeded")
        local = "uninstall cap in every funded market" in req["question"]
        for m, line in zip(projected, lines):
            s = m["secondary"]
            counts = (line["uninstalls"], line["installs"]) if local else (n, d)
            if (placement(m) != (line["scope_id"], line["ad_variant_id"]) or
                    m["primary"]["value"] != line["orders"] or
                    (s["numerator"], s["denominator"]) != counts or
                    s["aggregation"] != ("market" if local else "rollout") or
                    not 0 <= line["uninstalls"] <= line["installs"] or line["installs"] <= 0):
                errors.append("Projection differs from market counts")
    if balance < 0 or sum(funded.values()) + balance != money(req["budget_usd"]):
        errors.append("Budget mismatch")
    for test in row["comparisons_json"]:
        if test["status"] == "proposed":
            if len(set(test["arms"])) != 2 or not test["varied"] or not test["held_fixed"]:
                errors.append("Incomplete experimental controls")
            check_quote(test, balance, errors)
        else:
            if test["comparison_id"] not in refs:
                errors.append("Uncited comparison")
            roster = arms[test["comparison_id"]]
            if len(roster) != 2 or sorted(roster) != test["arms"] or set(test["arm_metrics"]) != set(roster):
                errors.append("Incorrect comparison arms")
                continue
            for name, items in test["arm_metrics"].items():
                ids = [did for m in items for did in m["delivery_ids"]]
                if sorted(ids) != sorted(roster[name]):
                    errors.append("Comparison arm differs from assignment records")
            finding = test["finding"]
            if len(test["varied"]) > 1 and "Individual effects are not isolated" not in finding:
                errors.append("Multiple changes require a whole-variant caveat")
            delta = re.search(r"Treatment minus control was ([+-]?\d+) qualifying outcomes", finding)
            values = [test["arm_metrics"][arm] for arm in sorted(roster)]
            if delta and (any(len(group) != 1 for group in values) or
                          int(delta[1]) != values[1][0]["qualifying_outcomes"] - values[0][0]["qualifying_outcomes"]):
                errors.append("Unsupported comparison outcome difference")
            if "Treatment fails the secondary limit" in finding and values[1][0]["secondary"]["meets_limit"] is not False:
                errors.append("Unsupported treatment failure")
            for arm in test["arm_metrics"].values():
                for m in arm:
                    check_metric(m, req, deliveries, refs, errors)


class Evaluator:
    def __init__(self, store):
        self.store = store
        self.replay = CampaignHarness(store)
        self.index = CreativeIndex(store.root)

    def evaluate(self, key, row, trace):
        errors, warnings = [], []
        try:
            self.check(key, row, trace, errors, warnings)
        except (KeyError, IndexError, ArithmeticError, ValueError, TypeError) as exc:
            errors.append("Invalid evidence or output structure " + type(exc).__name__)
        reasons = list(dict.fromkeys(errors + warnings))
        if not errors:
            req = self.store.requests[key]
            count = len(row["evidence_refs_json"])
            ntests = len(row["comparisons_json"])
            reasons.append(f"{count} sources through {req['as_of']}, {ntests} comparisons or proposals checked")
            if row["allocations_json"]:
                funded = {placement(a) for a in row["allocations_json"]}
                for metric in row["decision_metrics_json"]:
                    if placement(metric) in funded:
                        p, s = metric["primary"], metric["secondary"]
                        value = metric.get("audit_bounds", {}).get("worst_pct", s["value"])
                        reasons.append(f"{metric['ad_variant_id']} {p['name']} {p['value']}, "
                                       f"{s['name']} {value}% {s['operator']} {s['limit']}%")
                reasons.append(f"USD {row['unallocated_budget_usd']:.2f} left from {req['budget_usd']}")
            else:
                reasons.append(row["rationale"])
        return dict(case_id=key, verdict="FAIL" if errors else "REVIEW" if warnings else "PASS",
                    reasons=reasons,
                    steps=[e["step"] for e in trace])

    def check(self, key, row, trace, errors, warnings):
        req = self.store.requests[key]
        reference = self.replay.run(key)
        expected = reference["row"]
        evidence = reference["evidence"]
        steps = {e["step"] for e in trace}
        needed = {"plan", "client_brief", "performance", "rollout", "validated"}
        if reference["signals"]["completed"]:
            needed.add("recorded_comparison")
        if reference["signals"]["peers"]:
            needed.add("check_reference")
        if reference["reviews"] or reference["signals"]["opening"]:
            needed.add("creative_details")
        if reference["proposal"]:
            needed.add("experiment")
        if needed - steps or any(e["case_id"] != key for e in trace):
            errors.append("Missing tools or mixed trace")
        outputs = {e["step"]: e["output"] for e in trace}
        if outputs.get("client_brief") != self.store.briefs[req["campaign_id"]]:
            errors.append("Wrong client brief")
        if outputs["plan"]["as_of"] != req["as_of"] or outputs["plan"]["question"] != req["question"]:
            errors.append("Wrong cutoff or request")
        for code, name in {"A": "recorded_comparison", "B": "check_reference",
                           "C": "creative_details", "D": "experiment"}.items():
            if code in outputs["plan"]["letters"] and name not in steps and not any(
                    e["step"] == "skipped" and e["output"] == name for e in trace):
                errors.append("Unexecuted tool selection")
        scopes = {s["scope_id"]: s for s in evidence["scopes"]}
        deliveries = {d["delivery_id"]: d for s in scopes.values() for d in s["deliveries"]}
        if any(d["delivery_date"] > req["as_of"] or any(r["reported_on"] > req["as_of"]
               for t in ("outcome_reports", "secondary_reports", "ab_tests", "video_segment_metrics")
               for r in d[t]) for d in deliveries.values()):
            errors.append("Future evidence")
        seen = {d for m in outputs["performance"] for d in m["delivery_ids"]}
        if seen != {k for k,d in deliveries.items() if d["ad_source"] == "campaign"}:
            errors.append("Incorrect performance coverage")
        actual = {m["delivery_ids"][0]: m for m in outputs["performance"]}
        for m in calculate_metrics(evidence):
            entry = actual[m["delivery_ids"][0]]
            if any(entry.get(k) != v for k,v in m.items()):
                errors.append("Tool observation differs from dated reports")
        for event in trace:
            if event["step"] == "creative_details":
                ad = event["arguments"]["ad_id"]
                details = [dict(delivery_id=d["delivery_id"], detail=describe(self.index.inspect(d)))
                           for d in deliveries.values() if d["ad_id"] == ad]
                if not details or details != event["output"]:
                    errors.append("Creative observation differs from served media")
        if "recorded_comparison" in steps:
            findings = [{k:v for k,v in item.items() if k != "arm_metrics"}
                        for item in reference.get("comparisons", [])]
            if outputs["recorded_comparison"] != findings:
                errors.append("Recorded comparison differs from evidence")
        if "experiment" in steps and outputs["experiment"]["proposal"] != reference["proposal"]:
            errors.append("Experiment differs from design")
        if "check_reference" in steps and outputs["check_reference"]["benchmark"] != reference.get("benchmark", {}):
            errors.append("Reference mismatch")
        creative_ids = [e["arguments"]["ad_id"] for e in trace if e["step"] == "creative_details"]
        if creative_ids and (len(creative_ids) != len(set(creative_ids)) or
                             set(creative_ids) != {d["ad_id"] for d in deliveries.values()}):
            errors.append("Incomplete or duplicate creative inspections")
        if len(outputs["performance"]) != len(seen):
            errors.append("Duplicate performance observation")
        check_decision(evidence, row, errors, self.index)
        balance = money(row["unallocated_budget_usd"])
        focus = [event["output"] for event in trace if event["step"] == "rationale_focus"]
        if focus:
            try:
                if len(focus) != 1:
                    raise ValueError("Duplicate rationale selection.")
                selection = focus[0]
                rationale, card = focused_rationale(expected, selection["choice"])
                if selection != {"choice": selection["choice"], "card": card}:
                    raise ValueError("Evidence card mismatch.")
                expected = dict(expected, rationale=rationale)
            except (ValueError, KeyError, TypeError):
                errors.append("Unverified rationale focus")
        # Shared domain rules are replayed separately from the arithmetic above.
        for field in expected:
            if row[field] != expected[field]:
                errors.append("Source replay mismatch in " + field)
        if (outputs["rollout"]["bookings"] != row["allocations_json"] or outputs["validated"] != row
                or money(outputs["rollout"]["remaining_usd"]) != balance):
            errors.append("Trace and decision differ")
        if re.search(r"cheaper overall", row["rationale"], re.I):
            warnings.append("Check total spend versus unit cost")
        warnings.extend(reference["warnings"])
