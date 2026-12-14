"""Run a scored OpenAI pilot, then resume the remaining live cases."""
import argparse
from contextlib import closing
import csv
import hashlib
import json
import os
from pathlib import Path
import sys

from check_keys import candidates
from pilot import secret, providers, ModelHarness, EvidenceStore
from main import compact

HERE = Path(__file__).resolve().parent


def choose(name, variable):
    key = secret(variable)
    models = candidates(name, key)
    print(name, "model listing succeeded. This does not confirm free inference.")
    print(", ".join(models))
    model = input(f"Enter a listed {name} tool-calling model ID: ").strip()
    if model not in models:
        raise SystemExit("Model unavailable on this page. Stopped before inference.")
    os.environ[variable] = key
    return model


def save(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(compact(data), encoding="utf-8")
    temp.replace(path)


def run(store, models, check_only):
    with (store.root / "marketing_requests.csv").open(encoding="utf-8-sig", newline="") as f:
        ids = [r["case_id"] for r in csv.DictReader(f)]
    with (store.root / "output.csv").open(encoding="utf-8-sig", newline="") as f:
        fields = next(csv.reader(f))
    if len(ids) != 500 or len(set(ids)) != 500 or not set(ids) <= store.requests.keys():
        raise ValueError("Invalid scored request list")
    ids.sort(key=lambda k: k != "case_161")
    digest = hashlib.sha256(compact(models).encode())
    for base in (HERE, store.root, store.root / "campaign_briefs"):
        for path in sorted(base.iterdir()):
            if path.suffix in {".py", ".json", ".csv", ".jsonl", ".sqlite", ".md"} and path.is_file():
                if base == HERE and path.suffix == ".md":
                    continue
                digest.update(path.name.encode())
                with path.open("rb") as source:
                    digest.update(hashlib.file_digest(source, "sha256").digest())
    folder = HERE.parent / ".runs" / "live" / digest.hexdigest()[:16]
    print(len(ids), "scored requests. First case", ids[0], flush=True)
    if check_only:
        print("Local preflight only. No provider contacted.")
        return
    print("Run directory", folder)
    folder.mkdir(parents=True, exist_ok=True)
    agent = ModelHarness(store, *providers(*models))
    rows = []
    with (folder / "trace.jsonl").open("a", encoding="utf-8", newline="\n") as trace:
        def record(event):
            trace.write(compact(event) + "\n")
            trace.flush()
            print(event["case_id"], event["provider"], event["step"], event["reason"], flush=True)

        for i, key in enumerate(ids):
            path = folder / (key + ".json")
            if path.exists():
                state = json.loads(path.read_text(encoding="utf-8"))
            else:
                print(f"[{i+1}/500] {key}", flush=True)
                state = agent.run(key, trace=record)
            row = state["row"]
            if list(row) != fields or row["case_id"] != key or not state["usage"]:
                raise ValueError("Invalid live result")
            if not path.exists():
                save(path, state)
            rows.append(row)
            if i == 0:
                print(compact(row), state["warnings"], flush=True)
                if input("Review the pilot. Type RUN to continue through 500: ").strip() != "RUN":
                    return
    temp = folder / "preview.tmp"
    with temp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: compact(v) if k.endswith("_json") else v for k, v in row.items()})
    temp.replace(folder / "preview.csv")
    print("500 live rows saved. Independent evaluation pending.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="Check local inputs without network calls")
    parser.add_argument("--with-gemini", action="store_true", help="Enable Gemini fallback")
    args = parser.parse_args()
    models = []
    if not args.preflight:
        if not sys.stdin.isatty():
            raise SystemExit("Run in an interactive terminal.")
        models = [choose("OpenAI", "OPENAI_API_KEY")]
        if args.with_gemini:
            models.append(choose("Gemini", "GEMINI_API_KEY"))
        print("Selected models in order", models)
        if input("Type FREE only if free access is verified and paid overage is disabled: ").strip() != "FREE":
            raise SystemExit("Stopped before inference.")
    with closing(EvidenceStore()) as store:
        run(store, models, args.preflight)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        status = getattr(getattr(error, "response", None), "status_code", "")
        raise SystemExit(f"Stopped ({type(error).__name__} {status}). Completed checkpoints preserved.") from None
