"""Read-only views over campaign evidence and the recorded evaluation."""
import csv
import io
import json
from pathlib import Path

from creative import describe
from evaluation.main import Evaluator
from metrics import calculate_metrics
from scored import verify_csv
from workspace import HEADERS, upload

ROOT = Path(__file__).resolve().parent


def import_columns(text):
    if not isinstance(text, str) or len(text) > 300000:
        raise ValueError("Choose a CSV under 300 KB.")
    columns = next(csv.reader(io.StringIO(text.lstrip("\ufeff")), strict=True), [])
    if not columns or len(columns) > 100 or len(set(columns)) != len(columns) or any(not c.strip() for c in columns):
        raise ValueError("Supply up to 100 unique, nonempty column names.")
    return dict(columns=columns, required=HEADERS)


def audit_saved(store, keys):
    rows, records = {}, {}
    with (ROOT / "evaluation/traces.jsonl").open(encoding="utf8") as file:
        for line in file:
            record = json.loads(line)
            key = record["case_id"]
            if key in rows or record["events"][-1]["step"] != "validated":
                raise ValueError("Duplicate or incomplete trace.")
            records[key] = record
            rows[key] = record["events"][-1]["output"]
    if keys is not None and (not isinstance(keys, list) or not keys or
                             any(not isinstance(key, str) or key not in rows for key in keys)):
        raise ValueError("Choose one or more scored requests.")
    verify_csv(ROOT.parent / "output.csv", rows)
    evaluator = Evaluator(store)
    checked = []
    for key in dict.fromkeys(keys if keys is not None else rows):
        checked.append(evaluator.evaluate(key, rows[key], records[key]["events"]))
    return checked


def campaign_detail(workspace, key):
    if not isinstance(key, str) or key not in workspace.cases:
        raise ValueError("Choose a scored request.")
    evidence = workspace.store.retrieve(key)
    metrics = {(m["scope"]["scope_id"], m["ad_variant_id"]): m for m in calculate_metrics(evidence)}
    creatives = {}
    for scope in evidence["scopes"]:
        if not scope["fundable_scope"]:
            continue
        for delivery in scope["deliveries"]:
            ad = delivery["ad_id"]
            identity = scope["scope_id"], ad
            if identity not in creatives:
                metric = metrics.get(identity, {})
                creatives[identity] = dict(ad=ad, region=scope["region"], source=delivery["delivery_id"],
                    image=next((p for p in delivery["media"] if p.lower().endswith(".jpg")), ""),
                    observation=describe(workspace.index.inspect(delivery)),
                    primary=metric.get("primary"), secondary=metric.get("secondary"),
                    outcomes=metric.get("qualifying_outcomes"))
    req = evidence["request"]
    return dict(brief=evidence["brief"], creatives=list(creatives.values()),
                metric=req["secondary_metric"], limit=req["secondary_limit_pct"],
                operator=req["secondary_operator"], objective=req["objective"])


def validate_import(data, mapping):
    if not isinstance(data, dict) or not isinstance(data.get("csv"), str):
        raise ValueError("Choose a CSV.")
    if mapping is not None:
        if not isinstance(mapping, dict) or list(sorted(mapping)) != sorted(HEADERS):
            raise ValueError("Map every required field.")
        if any(not isinstance(v, str) for v in mapping.values()) or len(set(mapping.values())) != len(HEADERS):
            raise ValueError("Each required field needs a different source column.")
        source = csv.DictReader(io.StringIO(data["csv"].lstrip("\ufeff")), strict=True)
        if not source.fieldnames or len(set(source.fieldnames)) != len(source.fieldnames):
            raise ValueError("Use unique column names.")
        if not set(mapping.values()) <= set(source.fieldnames):
            raise ValueError("A mapped column is missing.")
        target = io.StringIO()
        currency = data.get("currency", "USD")
        if currency not in ("USD", "INR"):
            raise ValueError("Choose USD or INR.")
        writer = csv.writer(target)
        writer.writerow([k.replace("_usd", "_" + currency.lower()) for k in HEADERS])
        for i, row in enumerate(source):
            if i >= 200 or None in row or None in row.values():
                raise ValueError("Use up to 200 complete rows.")
            writer.writerow([row[mapping[k]] for k in HEADERS])
        data = dict(data, csv=target.getvalue())
    evidence = upload(data)
    return dict(upload=data, date=evidence["request"]["as_of"],
                rows=sum(len(s["deliveries"]) for s in evidence["scopes"]))
