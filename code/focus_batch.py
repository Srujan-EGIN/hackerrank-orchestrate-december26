"""Checkpoint evidence choices for all scored cases on the confirmed Groq Free project."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
import time
from zipfile import ZipFile

from evidence import EvidenceStore
from execution import PlannedAgent
from main import compact
from pilot import secret
from planning import MODEL, ROOT, groups, requests
from rationale_focus import FOCUS_PROMPT, focus_cards, focus_choices, focus_input

MAX_BATCH_BYTES = 9600
MIN_CALL_INTERVAL = 36


def request_cards(question, row):
    cards = focus_cards(row)
    representatives = {}
    for key, card in cards.items():
        representatives.setdefault(card["kind"], key)
    keys = list(dict.fromkeys([*representatives.values(), *cards]))[:4]
    compact_cards = {key:{**cards[key],"text":cards[key]["text"][:330]} for key in keys}
    short_question = question if len(question)<=650 else question[:430]+" ... "+question[-215:]
    return focus_input(short_question, compact_cards)


def focus_batches(questions, rows):
    batch = {}
    for key, question in questions.items():
        record = request_cards(question, rows[key])
        if not record["cards"]:
            raise ValueError("Missing grounded evidence for " + key)
        candidate = {**batch,key:record}
        if batch and (len(compact(candidate).encode("utf8"))>MAX_BATCH_BYTES or len(batch)>=22):
            yield batch
            batch = {}
        batch[key] = record
    if batch:
        yield batch


def plan_choices(batches, calls):
    choices, complete = {}, set()
    for call in calls:
        batch = call["batch"]
        if type(batch) is not int or not 0 <= batch < len(batches) or (
                call["prompt"] != FOCUS_PROMPT or
                call["model"] != MODEL or call["provider"] != "groq"):
            raise ValueError("Unexpected rationale ledger input.")
        expected = batches[batch]
        if call.get("allow_partial") is True:
            expected = {key:value for key,value in expected.items() if key not in choices}
        if not expected or call["input"] != expected:
            raise ValueError("Rationale request differs from unresolved cases.")
        if call["status"] in ("ok","partial"):
            if batch in complete:
                raise ValueError("Duplicate successful rationale batch.")
            partial = call["status"] == "partial"
            valid = focus_choices(call["response"], expected, allow_partial=partial)
            if partial and (call.get("allow_partial") is not True or not valid or valid.keys()==expected.keys()):
                raise ValueError("Invalid partial rationale result.")
            if choices.keys() & valid.keys():
                raise ValueError("Duplicate rationale choice.")
            choices.update(valid)
            if batches[batch].keys() <= choices.keys():
                complete.add(batch)
    return choices, complete


def baseline_rows(store, questions, routes):
    agent = PlannedAgent(store)
    batch_ids = {k:i for i,batch in enumerate(groups(questions)) for k in batch}
    return {key:agent.run(key, letters=routes[key], batch=batch_ids[key], trace=lambda event: None)["row"]
            for key in questions}


def run_remote(batches):
    from langchain_openai import ChatOpenAI
    from openai import APIStatusError
    digest = sha256(compact([MODEL, FOCUS_PROMPT, batches]).encode()).hexdigest()[:16]
    directory = ROOT/".runs"/"scored-focus"/digest
    directory.mkdir(parents=True, exist_ok=True)
    calls = [json.loads(path.read_text("utf8")) for path in sorted(directory.glob("call-*.json"))]
    choices, complete = plan_choices(batches, calls)
    model = ChatOpenAI(model=MODEL, base_url="https://api.groq.com/openai/v1",
        api_key=secret("GROQ_API_KEY"), reasoning_effort="low", temperature=0,
        timeout=70,max_retries=0,use_responses_api=False).bind(
            response_format={"type":"json_object"},max_completion_tokens=1300)
    print("Rationale ledger", directory, "batches", len(batches), flush=True)
    for index,batch in enumerate(batches):
        if index in complete:
            continue
        failures = 0
        while True:
            unresolved = {key:value for key,value in batch.items() if key not in choices}
            if calls:
                time.sleep(max(0,calls[-1]["finished"]+MIN_CALL_INTERVAL-time.time()))
            print(f"Rationale batch {index+1}/{len(batches)} ({len(unresolved)} cases)",flush=True)
            call = dict(batch=index,model=MODEL,provider="groq",input=unresolved,prompt=FOCUS_PROMPT,
                        started=time.time(),status="pending",tokens=None,allow_partial=True)
            path = directory/f"call-{len(calls):04}.json"
            with path.open("x",encoding="utf8") as output:
                output.write(compact(call))
            retry = False
            try:
                message = model.invoke([("system",FOCUS_PROMPT),("human",compact(unresolved))])
                call.update(tokens=message.usage_metadata,response=message.text)
                valid = focus_choices(message.text,unresolved,allow_partial=True)
                if not valid:
                    raise ValueError("No valid evidence choice in response.")
                choices.update(valid)
                call["status"] = "ok" if valid.keys()==unresolved.keys() else "partial"
            except APIStatusError as error:
                code = error.status_code
                call.update(status="rejected" if code==429 else "failed",http=code)
                retry = code==429
            except ValueError:
                call["status"] = "invalid"
                retry = True
            except Exception as error:
                call.update(status="failed",error=type(error).__name__)
            finally:
                call["finished"]=time.time()
                temp=path.with_suffix(".tmp")
                temp.write_text(compact(call),encoding="utf8")
                temp.replace(path)
                calls.append(call)
            print(call["status"], (call["tokens"] or {}).get("total_tokens"),flush=True)
            if call["status"]=="ok":
                break
            if call["status"]=="partial":
                failures=0
                continue
            failures+=1
            if not retry or failures>=3:
                raise SystemExit("Rationale batch paused. Completed choices are saved.")
    ledger=directory/"focus.jsonl"
    ledger.write_text("".join(compact(call)+"\n" for call in calls),encoding="utf8",newline="\n")
    print("Completed", sum(len(batch) for batch in batches), "cases", ledger,flush=True)


def main():
    from scored import replay_plans
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groq-free",action="store_true",required=True)
    parser.parse_args()
    questions=requests()
    with ZipFile(ROOT/"code.zip") as archive:
        calls=[json.loads(line) for line in archive.read("evaluation/planning.jsonl").splitlines()]
    with closing(EvidenceStore()) as store:
        rows=baseline_rows(store,questions,replay_plans(questions,calls))
    run_remote(list(focus_batches(questions,rows)))


if __name__=="__main__":
    main()
