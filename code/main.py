"""Run one campaign or a development preview of all scored requests."""
import argparse
from collections import Counter
from contextlib import closing
import csv
import json
from pathlib import Path

from evidence import DATA, EvidenceStore
from harness import CampaignHarness


def compact(data):
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def run_preview(harness, keys, folder):
    folder.mkdir(exist_ok=True, parents=True)
    counts = Counter()
    warnings = {}
    with (harness.store.root / "output.csv").open(encoding="utf-8-sig", newline="") as f:
        fields = next(csv.reader(f))
    with (folder / "preview.csv").open("w", encoding="utf-8", newline="") as csvfile, \
            (folder / "trace.jsonl").open("w", encoding="utf-8", newline="\n") as trace:
        writer = csv.DictWriter(csvfile, fieldnames=fields, lineterminator="\n")
        writer.writeheader()

        def record(event):
            counts[event["step"]] += 1
            trace.write(compact(event) + "\n")
            if len(keys) == 1:
                print(event["step"], event["reason"])

        for key in keys:
            state = harness.run(key, trace=record)
            row = state["row"]
            if list(row) != fields:
                raise ValueError(f"Unexpected output fields in {key}")
            writer.writerow({k: compact(v) if k.endswith("_json") else v for k, v in row.items()})
            if state["warnings"]:
                warnings[key] = state["warnings"]
            if len(keys) == 1:
                print(row["rationale"])
                print("Bookings", compact(row["allocations_json"]))
                (folder / "case.json").write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf8")
    summary = dict(cases=len(keys), steps=dict(counts), warnings=warnings,
                   runtime_model_calls=counts["model"] + counts["provider_error"])
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--case", help="Sample or scored case ID")
    group.add_argument("--all", action="store_true", help="Preview scored cases")
    parser.add_argument("--dataset", type=Path, default=DATA)
    args = parser.parse_args()
    with closing(EvidenceStore(args.dataset)) as store:
        if args.case:
            if args.case not in store.requests:
                parser.error("Unknown case ID")
            keys = [args.case]
        else:
            with (store.root / "marketing_requests.csv").open(encoding="utf-8-sig", newline="") as f:
                keys = [r["case_id"] for r in csv.DictReader(f)]
        directory = Path(__file__).resolve().parents[1] / ".runs" / (args.case or "scored")
        summary = run_preview(CampaignHarness(store), keys, directory)
        print(f"{len(keys)} previews, {len(summary['warnings'])} flagged for review. Files in {directory}")


if __name__ == "__main__":
    main()
