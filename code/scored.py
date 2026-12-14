"""Generate the scored CSV and reports through the planned-agent API."""
import argparse
from collections import Counter
from contextlib import closing
import csv
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from evaluation.main import Evaluator
from evidence import EvidenceStore, DATA
from execution import PlannedAgent
from focus_batch import baseline_rows, focus_batches, plan_choices
from main import compact
from planning import MODEL, PROMPT, ROOT, groups, parse, plan_all, requests
from rationale_focus import apply_focus

REPORTS = Path(__file__).resolve().parent / "evaluation"


def textfile(path, body):
    path.write_text(body + "\n", encoding="utf-8", newline="\n")


def token_report(calls, cases, digest, focus_calls=()):
    if not calls or any(c["model"] != MODEL or c["provider"] != "groq" or
                        c["status"] == "pending" for c in calls):
        raise ValueError("Incomplete or inconsistent planning ledger")
    totals = Counter()
    all_calls = [*calls, *focus_calls]
    for call in all_calls:
        counts = call["tokens"]
        if counts is None:
            if call.get("status") == "rejected" and call.get("http") == 429:
                continue
            raise ValueError("Missing usage metadata. Cannot certify complete token totals.")
        if counts["input_tokens"] + counts["output_tokens"] != counts["total_tokens"]:
            raise ValueError("Inconsistent token counts")
        for key in ("input_tokens", "output_tokens", "total_tokens"):
            totals[key] += counts[key]
    n = totals["total_tokens"]
    cells = f"{len(all_calls)} | {totals['input_tokens']} | {totals['output_tokens']} | {n} | {n/cases:.2f} | $0.00 | $0.00"
    phases = "The planning ledger includes all model attempts for this run."
    if focus_calls:
        rejected = sum(c.get("status") == "rejected" for c in focus_calls)
        phases = (f"Model attempts include {len(calls)} tool-planning calls and {len(focus_calls)} "
                  f"rationale-selection calls. Rejected quota requests without reported usage: {rejected}. "
                  "Token totals sum provider-reported usage.")
    return f"""# Token usage and cost

This run covers {cases} scored requests. The denominator for every per-request average is {cases}.
{phases} Python tools and evaluation use no model calls.

| Provider and model | Calls | Input | Output | Tokens | Tokens/request | Estimated cost | Cost/request |
|---|---:|---:|---:|---:|---:|---:|---:|
| Groq {MODEL} | {cells} |
| Overall | {cells} |

Average input {totals['input_tokens']/cases:.2f} and output {totals['output_tokens']/cases:.2f} tokens per request.
The estimate assumes the confirmed Groq Free plan. It excludes development pilots and local electricity.
Replaying the saved plans consumes no additional inference tokens.

CSV SHA-256 \x60{digest}\x60"""


def verdict_report(verdicts, digest):
    counts = Counter(v["verdict"] for v in verdicts)
    rows = ["# Scored campaign evaluation", "",
            f"{len(verdicts)} requests. {counts['PASS']} passed, {counts['REVIEW']} need review, {counts['FAIL']} failed.",
            "", "The evaluator checks trace coverage, dates, record counts, metric arithmetic, eligibility, "
            "budgets, comparisons, creative observations and priced test conditions. It also replays shared "
            "domain logic. Shared rule errors and subjective creative quality can escape these checks. "
            "REVIEW marks conservative holds or unresolved interpretation. FAIL blocks publication.",
            "", f"CSV SHA-256 \x60{digest}\x60", "", "| Case | Verdict | Reason | Steps |", "|---|---|---|---|"]
    for v in verdicts:
        reason = ". ".join(v["reasons"]).replace("|", "/").replace("\n", " ")
        steps = " → ".join(dict.fromkeys(v["steps"]))
        rows.append(f"| {v['case_id']} | {v['verdict']} | {reason} | {steps} |")
    return "\n".join(rows)


def fields():
    with (DATA / "output.csv").open(encoding="utf-8-sig", newline="") as f:
        return next(csv.reader(f))


def verify_csv(path, expected):
    header = fields()
    with path.open(encoding="utf8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != header:
            raise ValueError("Header mismatch")
        seen = set()
        for raw in reader:
            key = raw["case_id"]
            if key in seen or key not in expected or list(raw) != header:
                raise ValueError("Duplicate case, unexpected ID or extra fields")
            seen.add(key)
            for name in header:
                if name.endswith("_json"):
                    value = json.loads(raw[name])
                    if not isinstance(value, list) or not all(isinstance(x, dict) for x in value):
                        raise ValueError("Expected an array of objects")
                    if compact(value) != raw[name]:
                        raise ValueError("Noncompact JSON")
                    raw[name] = value
            raw["unallocated_budget_usd"] = float(raw["unallocated_budget_usd"])
            if raw != expected[key]:
                raise ValueError("Output changed during serialization")
        if seen != set(expected):
            raise ValueError("Incomplete case coverage")
    return sha256(path.read_bytes()).hexdigest()


def replay_plans(questions, calls):
    batches = list(groups(questions))
    routes = {}
    for c in calls:
        i = c["batch"]
        if c["input"] != batches[i] or c["prompt"] != PROMPT:
            raise ValueError("Unexpected planner input")
        if c["status"] == "ok":
            plan = parse(c["response"], c["input"])
            if routes.keys() & plan.keys():
                raise ValueError("Duplicate successful plan")
            routes.update(plan)
    if routes.keys() != questions.keys():
        raise ValueError("Incomplete plan ledger")
    return routes


def replay_focus(store, questions, routes, focus_calls):
    if focus_calls is None:
        return {}
    rows = baseline_rows(store, questions, routes)
    batches = list(focus_batches(questions, rows))
    choices, complete = plan_choices(batches, focus_calls)
    if len(complete) != len(batches) or choices.keys() != questions.keys():
        raise ValueError("Incomplete rationale ledger.")
    return choices


def generate(store, questions, calls, stage, focus_calls=None):
    if questions != requests() or any(store.requests[k]["question"] != q for k,q in questions.items()):
        raise ValueError("Scored request mismatch")
    routes = replay_plans(questions, calls)
    focused = replay_focus(store, questions, routes, focus_calls)
    batch_ids = {key: i for i, batch in enumerate(groups(questions)) for key in batch}
    agent, evaluator = PlannedAgent(store), Evaluator(store)
    header, rows, verdicts = fields(), {}, []
    csv_path = stage / "output.csv"
    textfile(stage / "planning.jsonl", "\n".join(compact(c) for c in calls))
    if focus_calls is not None:
        textfile(stage / "focus.jsonl", "\n".join(compact(c) for c in focus_calls))
    with csv_path.open("w", newline="", encoding="utf8") as out, \
            (stage / "traces.jsonl").open("w", newline="\n", encoding="utf8") as traces:
        writer = csv.DictWriter(out, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        for key in questions:
            events = []
            state = agent.run(key, letters=routes[key], batch=batch_ids[key], trace=events.append)
            row = state["row"]
            if focused:
                row, events = apply_focus(row, events, focused[key])
            if list(row) != header or row["case_id"] != key:
                raise ValueError("Unexpected row schema")
            rows[key] = row
            verdict = evaluator.evaluate(key, row, events)
            verdicts.append(verdict)
            if verdict["verdict"] != "PASS":
                print(key, verdict["verdict"], verdict["reasons"], flush=True)
            traces.write(compact(dict(case_id=key, events=events, evaluation=verdict)) + "\n")
            writer.writerow({k: compact(v) if k.endswith("_json") else v for k,v in row.items()})
            if len(rows) % 100 == 0:
                print(f"{len(rows)} cases evaluated", flush=True)
    digest = verify_csv(csv_path, rows)
    if any(v["verdict"] == "FAIL" for v in verdicts):
        raise ValueError("Evaluation failed. Existing submission unchanged.")
    textfile(stage / "evaluation.md", verdict_report(verdicts, digest))
    textfile(stage / "usage_report.md", token_report(calls, len(rows), digest, focus_calls or ()))
    return digest


def audit(store, questions, calls, focus_calls=None):
    """Read the submitted files without rewriting them or calling a model."""
    routes = replay_plans(questions, calls)
    focused = replay_focus(store, questions, routes, focus_calls)
    evaluator = Evaluator(store)
    rows, verdicts = {}, []
    batches = {k:i for i,b in enumerate(groups(questions)) for k in b}
    with (REPORTS / "traces.jsonl").open(encoding="utf8") as f:
        for line in f:
            record = json.loads(line)
            key, events = record["case_id"], record["events"]
            plan = events[0]["output"]
            if (key in rows or key not in routes or events[0]["step"] != "plan" or
                    plan["letters"] != routes[key] or plan["batch"] != batches[key] or
                    events[-1]["step"] != "validated"):
                raise ValueError("Invalid trace coverage or plan")
            seen_choices = [e["output"]["choice"] for e in events if e["step"] == "rationale_focus"]
            if seen_choices != ([focused[key]] if focused else []):
                raise ValueError("Rationale choice differs from the recorded model output.")
            rows[key] = events[-1]["output"]
            verdict = evaluator.evaluate(key, rows[key], events)
            if verdict != record["evaluation"] or verdict["verdict"] == "FAIL":
                raise ValueError("Verdict mismatch for " + key)
            verdicts.append(verdict)
    if rows.keys() != questions.keys():
        raise ValueError("Incomplete trace coverage")
    digest = verify_csv(ROOT / "output.csv", rows)
    for name, body in (("evaluation.md", verdict_report(verdicts, digest)),
                       ("usage_report.md", token_report(calls, len(rows), digest, focus_calls or ()))):
        if (REPORTS / name).read_text(encoding="utf8") != body + "\n":
            raise ValueError("Report mismatch " + name)
    print("Audit complete", Counter(v["verdict"] for v in verdicts), digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--groq-free", action="store_true", help="Allow missing plans on confirmed Groq Free")
    mode.add_argument("--replay", action="store_true", help="Use the packaged planning ledger offline")
    mode.add_argument("--audit", action="store_true", help="Verify the existing files offline, read only")
    parser.add_argument("--focus-ledger", type=Path, help="Use an explicit completed rationale ledger with --replay")
    parser.add_argument("--candidate", type=Path, help="Write the run to a new directory instead of publishing")
    args = parser.parse_args()
    questions = requests()
    focus_calls = None
    if args.focus_ledger and not args.replay:
        parser.error("--focus-ledger requires --replay")
    if args.candidate and not args.replay:
        parser.error("--candidate requires --replay")
    if args.replay or args.audit:
        calls = [json.loads(s) for s in (REPORTS / "planning.jsonl").read_text(encoding="utf8").splitlines()]
        focus_path = args.focus_ledger or REPORTS / "focus.jsonl"
        if args.focus_ledger or focus_path.is_file():
            focus_calls = [json.loads(s) for s in focus_path.read_text(encoding="utf8").splitlines()]
        if args.audit:
            with closing(EvidenceStore()) as store:
                audit(store, questions, calls, focus_calls)
            return
    else:
        if (REPORTS / "focus.jsonl").exists():
            parser.error("This submission has a rationale ledger. Use --replay or plan in a clean checkout.")
        _, calls = plan_all(questions, allow_calls=args.groq_free)
    if args.candidate:
        args.candidate.mkdir(parents=True, exist_ok=False)
        with closing(EvidenceStore()) as store:
            digest = generate(store, questions, calls, args.candidate, focus_calls)
        print("Candidate ready", digest)
        return
    with TemporaryDirectory(dir=ROOT) as folder, closing(EvidenceStore()) as store:
        stage = Path(folder)
        digest = generate(store, questions, calls, stage, focus_calls)
        artifacts = ["planning.jsonl", "traces.jsonl", "evaluation.md", "usage_report.md"]
        if focus_calls is not None:
            artifacts.append("focus.jsonl")
        for name in artifacts:
            (stage / name).replace(REPORTS / name)
        (stage / "output.csv").replace(ROOT / "output.csv")
        print("Published 500 cases", digest)


if __name__ == "__main__":
    main()
