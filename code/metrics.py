"""Calculate evidence-backed metrics without selecting rollout winners."""
from decimal import Decimal
import re


def number(value):
    return Decimal(str(value))


def display(value):
    return None if value is None else float(round(value, 2))


def snapshot(rows, cutoff, field):
    visible = [row for row in rows if row["reported_on"] <= cutoff]
    if not visible:
        return None, "unavailable"
    latest = max(row["reported_on"] for row in visible)
    candidates = [row for row in visible if row["reported_on"] == latest]
    if len(candidates) != 1:
        return None, "unavailable"
    row = candidates[0]
    if row[field] is None:
        return row, "pending" if row["settles_on"] else "unavailable"
    if (row["settles_on"] or "") > cutoff:
        return row, "partial_window"
    return row, "confirmed"


def select_reports(request, delivery):
    cutoff = request["as_of"]
    outcomes = [row for row in delivery["outcome_reports"]
                if row["stage"] == "outcome" and row["event"] == request["success_event"]]
    if "signed seven-day reconciliation" in request["question"].lower():
        outcomes = [row for row in outcomes if "signed seven-day reconciliation"
                    in (row["measurement_definition"] or "").lower()]
    secondary = [row for row in delivery["secondary_reports"]
                 if row["metric"] == request["secondary_metric"]]
    return snapshot(outcomes, cutoff, "count"), snapshot(secondary, cutoff, "numerator")


def secondary_metric(request, numerator, denominator, status):
    op = request["secondary_operator"]
    limit = number(request["secondary_limit_pct"])
    value = passed = None
    if numerator is not None and denominator and denominator > 0:
        scaled = number(numerator) * 100
        value = display(scaled / denominator)
        if status == "confirmed":
            # Compare before rounding, including at an exact boundary.
            passed = {"<=": scaled <= limit * denominator,
                      ">=": scaled >= limit * denominator}[op]
    elif status != "pending":
        status = "unavailable"
    return dict(name=request["secondary_metric"], operator=op, limit=float(limit),
                numerator=numerator, denominator=denominator,
                value=value, unit="percent", status=status, meets_limit=passed)


def finance_terms(request, scope, ad):
    """Return contribution, source and optional fixed reservation price."""
    if request["outcome_value_usd"]:
        return number(request["outcome_value_usd"]), request["case_id"], None
    question = request["question"]
    effective = re.search(r"published and effective on (\d{4}-\d\d-\d\d)", question)
    if effective and effective[1] <= request["as_of"]:
        terms = re.findall(r"\$([\d.]+)(?: per qualifying unit)? for (ad_\d+)", question)
        for value, key in terms:
            if key == ad:
                return number(value), request["case_id"], None
    for row in reversed(scope["limits"]):
        if row["ad_id"] != ad or max(row["effective_on"], row["reported_on"]) > request["as_of"]:
            continue
        term = re.search(r"Contribution is \$([\d.]+) per qualifying order", row["reason"] or "")
        if term:
            return number(term[1]), row["limit_id"], number(row["max_spend_usd"])
    return None, None, None


def primary_metric(request, spend, count, status, terms, details):
    name = request["objective"]
    value = None
    unit = "USD"
    if name == "max_confirmed_outcomes":
        unit, value = "count", count
    elif name == "cost_per_outcome":
        if count:
            value = display(spend / count)
    elif name == "net_value":
        contribution, source, price = terms
        if contribution is not None and count is not None and status == "confirmed":
            incentive = number(request["incentive_cost_usd"] or 0)
            details.update(unit_contribution_usd=float(contribution), incentive_usd=float(incentive),
                           finance_source_id=source)
            if price is not None:
                if spend <= 0:
                    return dict(name=name, unit=unit, value=None, status="unavailable")
                count = int(price * count // spend)
                spend, status = price, "projected"
                details.update(projected_outcomes=count, reservation_usd=float(price))
            value = display(count * (contribution - incentive) - spend)
    else:
        raise ValueError(f"Unknown objective {name}")
    if value is None and status == "confirmed":
        status = "unavailable"
    return dict(name=name, unit=unit, value=value, status=status)


def calculate(request, scope, deliveries):
    """Pass one delivery, or an explicitly comparable cohort for the same placement."""
    if not deliveries:
        raise ValueError("No deliveries")
    ad = deliveries[0]["ad_id"]
    ids = [d["delivery_id"] for d in deliveries]
    if (len(set(ids)) != len(ids) or scope["case_id"] != request["case_id"]
            or any(d["ad_id"] != ad or d["scope_id"] != scope["scope_id"]
                   or d["delivery_date"] > request["as_of"] or d["ad_source"] != "campaign"
                   for d in deliveries)):
        raise ValueError("Duplicate, future or incompatible delivery")
    pairs = [select_reports(request, d) for d in deliveries]
    if len(pairs) > 1:
        states = {a[1] for a, _ in pairs}
        if (states not in ({"confirmed"}, {"pending"})
                or any(b[1] != "confirmed" for _, b in pairs)):
            raise ValueError("Cannot pool unsettled reports")
        if states == {"pending"} or any(d["ab_tests"] for d in deliveries):
            # The verified roster permits pooled secondary counts even when the
            # primary result is pending. Refill cohorts lack this guarantee.
            assignments = [{(a["comparison_id"], a["arm_id"]) for a in d["ab_tests"]
                            if "mutually exclusive assignment roster" in a["held_fixed"].lower()
                            or "assigned treatment has multiple deliveries" in a["assignment_method"].lower()}
                           for d in deliveries]
            if not set.intersection(*assignments):
                raise ValueError("No common disjoint assignment roster")
        if len({b[0]["window_days"] for _, b in pairs}) != 1:
            raise ValueError("Cannot pool different review windows")
        if any(not b[0]["denominator"] for _, b in pairs):
            raise ValueError("Cannot pool undefined rates")
        definitions = {a[0]["measurement_definition"] for a, _ in pairs}
        if len(definitions) != 1 and not (
                all(d["ab_tests"] for d in deliveries)
                and all(not text or text.startswith("Signed return reconciliation.")
                        for text in definitions)):
            raise ValueError("Cannot pool differing measurement definitions")
    (_, primary_status), (_, secondary_status) = pairs[0]

    def total(index, field):
        rows = [pair[index][0] for pair in pairs]
        if all(row is not None and row[field] is not None for row in rows):
            return sum(row[field] for row in rows)

    spend = sum(number(d["spend_usd"]) for d in deliveries)
    count = total(0, "count")
    num, den = total(1, "numerator"), total(1, "denominator")
    result = dict(ad_variant_id=ad, scope={"scope_id": scope["scope_id"]},
                  delivery_ids=ids, spend_usd=float(spend), qualifying_outcomes=count,
                  report_ids=[r["report_id"] for pair in pairs for r, _ in pair if r])
    terms = finance_terms(request, scope, ad) if request["objective"] == "net_value" else None
    result["primary"] = primary_metric(request, spend, count, primary_status, terms, result)
    result["secondary"] = secondary_metric(request, num, den, secondary_status)
    return result


def calculate_metrics(evidence):
    """Historical diagnostics include ineligible client placements, never peers."""
    return [calculate(evidence["request"], scope, [delivery])
            for scope in evidence["scopes"] if scope["case_id"] is not None
            for delivery in scope["deliveries"]]
