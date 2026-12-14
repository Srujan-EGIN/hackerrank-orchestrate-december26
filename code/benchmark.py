"""Check whether the requested reference supports an engagement target."""
from datetime import date
import re


DIMENSIONS = ("country", "region", "audience", "platform", "channel", "device",
              "os", "language", "age_band")


def extract(scope, delivery, report):
    definition = report["measurement_definition"] or ""
    dates = re.search(r"Reporting window (\d{4}-\d\d-\d\d) through (\d{4}-\d\d-\d\d)", definition)
    window = None
    if dates:
        window = (date.fromisoformat(dates[2]) - date.fromisoformat(dates[1])).days + 1
    denominator = delivery["impressions"]
    denominator_id = delivery["delivery_id"]
    if report["event"] == "landing_engaged_session":
        sessions = next((r for r in delivery["outcome_reports"] if r["event"] == "landing_page_session"), None)
        denominator = sessions and sessions["count"]
        denominator_id = sessions and sessions["report_id"]
    return dict(delivery_id=delivery["delivery_id"], report_id=report["report_id"],
                denominator_id=denominator_id, brand=delivery["brand"], event=report["event"],
                definition=definition, days=window, numerator=report["count"], denominator=denominator,
                rate_pct=round(100 * report["count"] / denominator, 3)
                if denominator and report["count"] is not None else None,
                dimensions={k: scope[k] for k in DIMENSIONS})


def benchmark(evidence, reference_id):
    reference = baseline = None
    for scope in evidence["scopes"]:
        for d in scope["deliveries"]:
            for r in d["outcome_reports"]:
                if r["event"] not in ("outbound_click", "engagement_interaction", "landing_engaged_session"):
                    continue
                if d["delivery_id"] == reference_id:
                    reference = extract(scope, d, r)
                elif scope["fundable_scope"] and r["event"] == "outbound_click":
                    baseline = extract(scope, d, r)
    if not reference or not baseline:
        return dict(comparable=False, reason="No matched engagement report by cutoff.",
                    reference=reference, baseline=baseline)
    differences = [k for k in DIMENSIONS if reference["dimensions"][k] != baseline["dimensions"][k]]
    if reference["event"] != baseline["event"]:
        differences.append("event")
    if reference["days"] != baseline["days"] or not reference["days"]:
        differences.append("window length")
    if reference["definition"].split("Reporting window")[0] != baseline["definition"].split("Reporting window")[0]:
        differences.append("measurement definition")
    if None in (reference["rate_pct"], baseline["rate_pct"]):
        differences.append("missing rate")
    reason = ("Use for outbound click-through only. Both extracts use matching placement, audience and window length."
              if not differences else "Reject the benchmark. Differences in " + ", ".join(differences) + ".")
    return dict(comparable=not differences, reason=reason, reference=reference, baseline=baseline)
