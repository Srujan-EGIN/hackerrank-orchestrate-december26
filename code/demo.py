"""Read-only adapter from published run artifacts to the chat view."""
import csv
import json
from pathlib import Path


def examples(store, catalog):
    root = Path(__file__).resolve().parent
    with (root.parent / "output.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    selected = {}
    # Prioritize campaign examples with a creative or experiment to explore.
    for row in rows:
        key = row["case_id"]
        case = catalog[key]
        rating = (row["creative_recommendations_json"] != "[]") + (row["comparisons_json"] != "[]")
        if rating > selected.get(case["campaign"], (-1,))[0]:
            selected[case["campaign"]] = (rating, row)
    wanted = {row["case_id"] for _, row in selected.values()}
    traces = {}
    with (root / "evaluation/traces.jsonl").open(encoding="utf8") as stream:
        for line in stream:
            record = json.loads(line)
            if record["case_id"] in wanted:
                traces[record["case_id"]] = [
                    dict(id=i, name=e["step"], kind="recorded", status="done", summary=e["reason"])
                    for i, e in enumerate(record["events"], 1)]
    results = []
    for _, row in selected.values():
        key = row["case_id"]
        case = catalog[key]
        req = store.requests[key]
        regions = {s["scope_id"]:s["region"] for s in store._rows(
            "SELECT scope_id,region FROM case_scopes WHERE case_id=?", key)}
        bookings = json.loads(row["allocations_json"])
        placements = []
        for m in json.loads(row["decision_metrics_json"]):
            ad, sid = m["ad_variant_id"], m["scope"]["scope_id"]
            booked = sum(b["allocation_usd"] for b in bookings
                         if b["ad_variant_id"] == ad and b["scope"]["scope_id"] == sid)
            placements.append(dict(ad=ad, region=regions.get(sid), booked=booked, primary=m["primary"],
                                   secondary=m["secondary"], reason="See the scored rationale and evidence."))
        remaining = float(row["unallocated_budget_usd"])
        budget = float(case["budget"])
        metric = req["secondary_metric"]
        limit = float(req["secondary_limit_pct"])
        results.append(dict(case, recorded=True, settings={}, toolSteps=traces[key],
            placements=placements, budget=budget, remaining=remaining, metric=metric, limit=limit,
            condition=f'{metric} {req["secondary_operator"]} {limit:g}%', objective=req["objective"],
            outcome=req["success_event"], brief=store.briefs[case["campaign"]],
            answer=row["rationale"], headline=f'${budget-remaining:,.2f} allocated for {case["brand"]}',
            comparisons=json.loads(row["comparisons_json"]), evidence=json.loads(row["evidence_refs_json"]),
            creative=json.loads(row["creative_recommendations_json"]), row=dict(allocations_json=bookings)))
    return results
