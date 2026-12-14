"""Run a bounded explanation pilot without changing the submission."""
import argparse
from contextlib import closing
import json
from pathlib import Path
from tempfile import mkdtemp
from zipfile import ZipFile

from evaluation.main import Evaluator
from evidence import EvidenceStore
from execution import PlannedAgent
from main import compact
from pilot import secret
from planning import MODEL, ROOT
from rationale_focus import FOCUS_PROMPT, apply_focus, focus_cards, focus_choices, focus_input


def sample_cases(agent, records, size):
    """Choose different campaigns with several relevant evidence cards."""
    selected, seen = {}, set()
    for record in records:
        key = record["case_id"]
        plan = record["events"][0]["output"]
        row = record["events"][-1]["output"]
        cards = focus_cards(row)
        if len(cards) < 2:
            continue
        cohort = (agent.store.requests[key]["campaign_id"], *sorted({c["kind"] for c in cards.values()}))
        if cohort in seen:
            continue
        seen.add(cohort)
        events = []
        actual = agent.run(key, letters=plan["letters"], batch=plan["batch"], trace=events.append)["row"]
        if row != actual:
            raise ValueError("Pilot baseline differs from the saved decision.")
        selected[key] = actual, events
        if len(selected) == size:
            return selected
    raise ValueError("Too few cases with multiple eligible cards.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groq-free", action="store_true", required=True)
    parser.add_argument("--cases", type=int, choices=range(2, 9), default=6)
    args = parser.parse_args()
    from langchain_openai import ChatOpenAI
    with ZipFile(ROOT / "code.zip") as archive:
        records = [json.loads(line) for line in archive.read("evaluation/traces.jsonl").splitlines()]
    with closing(EvidenceStore()) as store:
        cases = sample_cases(PlannedAgent(store), records, args.cases)
        batch = {key:focus_input(store.requests[key]["question"], focus_cards(row))
                 for key, (row, _) in cases.items()}
        model = ChatOpenAI(model=MODEL, base_url="https://api.groq.com/openai/v1",
                           api_key=secret("GROQ_API_KEY"), temperature=0, reasoning_effort="low",
                           timeout=45, max_retries=0, use_responses_api=False).bind(
                               response_format={"type":"json_object"}, max_completion_tokens=900)
        output = Path(mkdtemp(prefix="focus-pilot-", dir=ROOT/".runs"))
        message = model.invoke([("system",FOCUS_PROMPT),("human",compact(batch))])
        (output/"call.json").write_text(compact(dict(model=MODEL,prompt=FOCUS_PROMPT,
            input=batch,response=message.text,tokens=message.usage_metadata))+"\n",encoding="utf8")
        choices = focus_choices(message.text, batch)
        evaluator = Evaluator(store)
        verdicts = []
        for key, (row, events) in cases.items():
            revised, trace = apply_focus(row, events, choices[key])
            verdict = evaluator.evaluate(key, revised, trace)
            verdicts.append(dict(case_id=key, baseline=row["rationale"], row=revised,
                                 trace=trace, evaluation=verdict))
            print(key, verdict["verdict"], trace[-2]["output"]["card"]["kind"],
                  "changed:", revised["rationale"] != row["rationale"])
        (output/"results.json").write_text(json.dumps(verdicts,indent=2)+"\n",encoding="utf8")
        print("Pilot results", output.relative_to(ROOT), "tokens", message.usage_metadata)
        if any(item["evaluation"]["verdict"]=="FAIL" for item in verdicts):
            raise SystemExit(1)


if __name__=="__main__":
    main()
