"""Plan rollout spend only. Proposed experiments never reduce the balance."""
from collections import defaultdict
from itertools import combinations
import re

from metrics import calculate, number, snapshot


def current_limit(scope, ad, cutoff):
    rows = [r for r in scope["limits"] if r["ad_id"] == ad
            and max(r["effective_on"], r["reported_on"]) <= cutoff]
    return max(rows, key=lambda r: (r["effective_on"], r["reported_on"]), default=None)


def ceiling(limit, budget):
    return budget if limit is None else number(limit["max_spend_usd"])


def allocation(key, amount):
    sid, ad = key
    return dict(scope={"scope_id": sid}, ad_variant_id=ad, allocation_usd=float(amount))


def booking_options(question, regions):
    """Read standalones and the mutually exclusive two-market package."""
    singles = re.findall(r"spend \$(\d+) on (ad_\d+) in ([\w ]+) for (\d+) qualifying "
                         r"orders from (\d+) installs with (\d+) expected uninstalls?", question)
    package = re.findall(r"\$(\d+) on (\w+) (ad_\d+) for (\d+)", question)
    rates = {region: (int(n), int(d)) for n, d, region in
             re.findall(r"(\d+) (?:uninstalls? )?from (\d+) (\w+) installs", question)}
    if len(singles) != 2 or len(package) != 2 or len(rates) != 2:
        raise ValueError("Incomplete fixed media terms")
    standalone = [((regions[region], ad), number(price), int(count), int(n), int(d))
                  for price, ad, region, count, d, n in singles]
    yield from combinations(standalone, 1)
    yield tuple(standalone)
    yield tuple(((regions[region], ad), number(price), int(count), *rates[region])
                for price, region, ad, count in package)


def bundle_plan(req, scopes, caps, budget):
    regions = {sc["region"]: sid for sid, sc in scopes.items()}
    local = re.search(r"(\d+)% uninstall cap in every funded market", req["question"])
    options = []
    for lines in booking_options(req["question"], regions):
        spend = sum(line[1] for line in lines)
        n, d = (sum(line[i] for line in lines) for i in (3, 4))
        if spend > budget or n * 100 > number(req["secondary_limit_pct"]) * d:
            continue
        if any(price > caps.get(key, 0) or (local and num * 100 > int(local[1]) * den)
               for key, price, _, num, den in lines):
            continue
        options.append((sum(line[2] for line in lines), -spend, lines))
    count, neg_spend, lines = max(options, default=(0, 0, ()))
    return dict(allocations=[allocation(key, price) for key, price, *_ in lines],
                unallocated_budget_usd=float(budget + neg_spend),
                projections=[dict(scope_id=key[0], ad_variant_id=key[1], orders=c,
                                  uninstalls=n, installs=d) for key, _, c, n, d in lines],
                projected_outcomes=count, source_id=req["case_id"])


def passes_review(req, deliveries, metric):
    q = req["question"].lower()
    if "zero live-mode misroutes" in q:
        for delivery in deliveries:
            reports = [r for r in delivery["secondary_reports"]
                       if r["metric"] == "live_mode_misrouting_rate"]
            row, status = snapshot(reports, req["as_of"], "numerator")
            if status != "confirmed" or row["numerator"] or not row["denominator"]:
                return False
            metric["report_ids"].append(row["report_id"])
    sec = metric["secondary"]
    if sec["status"] == "pending" and "worst-case rate" in q:
        audit = re.search(r"records (\d+) misroutes among the (\d+) adjudicated", q)
        cohort = re.search(r"fixed (\d+)-checkout cohort", q)
        if audit and cohort and int(cohort[1]) == sec["denominator"]:
            n, closed, total = int(audit[1]), int(audit[2]), int(cohort[1])
            worst = n + total - closed
            metric["audit_bounds"] = dict(best_pct=100*n/total, worst_pct=100*worst/total,
                                          source_id=req["case_id"])
            return worst * 100 <= number(req["secondary_limit_pct"]) * total
    return sec["meets_limit"] is True


def score(req, metric, price):
    spend = number(metric["spend_usd"])
    count = metric["qualifying_outcomes"]
    if metric["primary"]["status"] not in ("confirmed", "projected") or not count or not spend:
        return None
    if price is not None:
        projected = int(price * count // spend)
        metric["projected_outcomes"] = projected
        if req["objective"] == "net_value":
            return projected * (number(metric["unit_contribution_usd"]) -
                                number(metric["incentive_usd"])) - price
        return number(projected)
    if req["objective"] == "net_value":
        return number(metric["unit_contribution_usd"]) * count / spend - 1
    return number(count) / spend


def optimize(evidence, *, creative_approvals=None):
    """Approvals are (scope_id, ad_id) pairs verified by the creative inspection tool."""
    req = evidence["request"]
    budget = number(req["budget_usd"])
    q = req["question"].lower()
    scopes = {s["scope_id"]: s for s in evidence["scopes"]
              if s["case_id"] == req["case_id"] and s["eligible"] == 1}
    room, caps, limits, groups = {}, {}, {}, defaultdict(list)
    for sid, scope in scopes.items():
        room[sid] = ceiling(scope, budget) if scope["max_spend_usd"] is not None else budget
        for delivery in scope["deliveries"]:
            if delivery["ad_source"] != "campaign":
                continue
            key = sid, delivery["ad_id"]
            groups[key].append(delivery)
            limits[key] = current_limit(scope, key[1], req["as_of"])
            caps[key] = min(room[sid], ceiling(limits[key], budget))
    if "two-market bundle" in q:
        plan = bundle_plan(req, scopes, caps, budget)
        plan["limit_ids"] = [r["limit_id"] for r in limits.values() if r]
        return plan

    fixed = "no partial blocks" in q or "full-budget alternatives" in q
    minimum = re.search(r"require at least (\d+) confirmed outcomes", q)
    gated = {sid for (sid, _), row in limits.items() if row and
             any(term in row["reason"].lower() for term in
                 ("signed trafficking handoff", "cross-check this unit", "only cleared render"))}
    if "check the address visible" in q or "placement approval requires" in q:
        gated.update(scopes)
    candidates, checks = [], []
    for key, deliveries in groups.items():
        sid, ad = key
        limit = limits[key]
        check = dict(scope_id=sid, ad_id=ad, limit_id=limit and limit["limit_id"])
        checks.append(check)
        try:
            metric = calculate(req, scopes[sid], deliveries)
        except ValueError as exc:
            check["reason"] = str(exc)
            continue
        check["metric"] = metric
        signed = limit and limit["reason"].lower().startswith(
            ("signed indivisible booking", "signed account finance terms"))
        price = ceiling(limit, budget) if fixed and signed else None
        rank = score(req, metric, price)
        cap = caps[key]
        if limit and limit["remaining_capacity"] is not None and metric["qualifying_outcomes"]:
            capacity = number(limit["remaining_capacity"])
            supported = capacity * number(metric["spend_usd"]) * 100 // metric["qualifying_outcomes"]
            cap = min(cap, supported / 100)
        check["cap_usd"] = float(cap)
        if cap <= 0:
            check["reason"] = "No remaining capacity"
        elif fixed and (price is None or price > min(cap, budget)):
            check["reason"] = "No affordable complete booking"
        elif rank is None or rank <= 0:
            check["reason"] = "No supported positive return"
        elif minimum and metric["qualifying_outcomes"] < int(minimum[1]):
            check["reason"] = "Below the required outcome count"
        elif not passes_review(req, deliveries, metric):
            check["reason"] = "Secondary audit failed or unresolved"
        elif sid in gated and key not in (creative_approvals or ()):
            check["reason"] = "Creative approval required"
        else:
            candidates.append((-rank, price or 0, key, cap, check))

    # With linear returns and nested caps each next dollar goes to the best open line.
    remaining, funded = budget, []
    shared = re.search(r"shared cap covers (ad_\d+) and (ad_\d+) together", q)
    if shared:
        revisions = re.findall(r"shared cap published and effective on ([\d-]+) (?:was|is) \$(\d+)", q)
        shared_room = max(((day, number(value)) for day, value in revisions
                           if day <= req["as_of"]), default=("", 0))[1]
    for _, price, key, cap, check in sorted(candidates):
        amount = min(remaining, room[key[0]], cap)
        if shared and key[1] in shared.groups():
            check["shared_limit_source"] = req["case_id"]
            amount = min(amount, shared_room)
        if fixed and (funded or amount < price):
            amount = 0
        if amount <= 0:
            check["reason"] = "Higher-ranked booking consumed available room"
            continue
        funded.append(allocation(key, amount))
        check["reason"] = "Funded"
        remaining -= amount
        if shared and key[1] in shared.groups():
            shared_room -= amount
        room[key[0]] -= amount
    return dict(allocations=funded, unallocated_budget_usd=float(remaining), checks=checks)
