"""Interactive scenarios. The scored inputs and saved plans remain read-only."""
import csv
import io
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation

from chat_agent import Activity, investigate

from agent import Investigation
from creative import CreativeIndex
from harness import assemble, completed, validate
from evaluation.main import check_decision

TEMPLATE = """ad_id,region,spend_usd,outcomes,secondary_numerator,secondary_denominator,cap_usd,reported_on
summer_a,London,240,40,3,100,400,2026-05-01
summer_b,London,300,60,8,100,250,2026-05-01
"""
HEADERS = TEMPLATE.splitlines()[0].split(",")


def numeric(value, field, maximum=100000000, places=2):
    try:
        text = str(value).strip()
        if not re.fullmatch(r"\d{1,12}(?:\.\d{1,2})?", text):
            raise ValueError
        n = Decimal(text)
        if not 0 <= n <= maximum or n.as_tuple().exponent < -places:
            raise ValueError
        return int(n) if not places else float(n)
    except (ValueError, InvalidOperation):
        raise ValueError(f"Check {field}. Use a number from 0 to {maximum} with at most {places} decimals.") from None


def label(value, field):
    if not isinstance(value, str) or not value.strip() or len(value) > 90 or not value.isprintable():
        raise ValueError(f"Provide a short {field}.")
    return value.strip()


def upload(data):
    if not isinstance(data, dict) or not isinstance(data.get("csv"), str):
        raise ValueError("Select a campaign CSV.")
    brand = label(data.get("name"), "campaign name")
    event = label(data.get("outcome"), "qualifying outcome")
    metric = label(data.get("metric"), "secondary metric")
    goal = data.get("objective", "cost_per_outcome")
    if goal not in ("cost_per_outcome", "max_confirmed_outcomes"):
        raise ValueError("Choose a supported goal.")
    op = data.get("operator", "<=")
    if op not in ("<=", ">="):
        raise ValueError("Choose a minimum or maximum percentage.")
    req = dict(case_id="custom", campaign_id="upload", question="Allocate the available budget.",
               budget_usd=str(numeric(data.get("budget"), "budget")), objective=goal, success_event=event,
               secondary_metric=metric, secondary_operator=op, outcome_value_usd="", incentive_cost_usd="",
               secondary_limit_pct=str(numeric(data.get("limit"), "limit", 100)))
    reader = csv.DictReader(io.StringIO(data["csv"].lstrip("\ufeff")), strict=True)
    currency = data.get("currency","USD")
    if currency not in ("USD","INR"):
        raise ValueError("Choose USD or INR.")
    if reader.fieldnames != [k.replace("_usd", "_"+currency.lower()) for k in HEADERS]:
        raise ValueError("Use the exact column names and order in the CSV template.")
    # The existing engine uses nominal units throughout. Never mix or convert currencies.
    reader.fieldnames = HEADERS
    max_cost = data.get("maxCost")
    ceiling = Decimal(str(numeric(max_cost, "maximum cost per outcome"))) if max_cost not in ("", None) else None
    if ceiling is not None and ceiling <= 0:
        raise ValueError("Use a positive maximum cost per outcome.")
    scopes, seen, cutoff = {}, set(), ""
    for i, row in enumerate(reader, 2):
        if i > 201:
            raise ValueError("This workspace accepts up to 200 campaign rows.")
        try:
            if None in row or None in row.values():
                raise ValueError("Unexpected column count.")
            ad = row["ad_id"].strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,50}", ad):
                raise ValueError("Use letters, numbers, hyphens or underscores for ad_id.")
            region = label(row["region"], "region")
            pair = region.casefold(), ad.casefold()
            if pair in seen:
                raise ValueError("Use one aggregate row per ad and region.")
            seen.add(pair)
            try:
                when = date.fromisoformat(row["reported_on"]).isoformat()
            except ValueError:
                raise ValueError("Use YYYY-MM-DD for reported_on.") from None
            cutoff = max(cutoff, when)
            spend = numeric(row["spend_usd"], "spend")
            cap = numeric(row["cap_usd"], "cap")
            count, n, den = [numeric(row[k], k, places=0) for k in HEADERS[3:6]]
            if ceiling is not None and Decimal(str(spend)) > ceiling * count:
                cap = 0
            if not spend or not den or n > den:
                raise ValueError("Spend and denominator must be positive. Numerator cannot exceed denominator.")
            sc = scopes.setdefault(pair[0], dict(scope_id=f"scope_{len(scopes)+1}", case_id="custom",
                eligible=1, fundable_scope=True, region=region, audience="Uploaded audience", channel="Campaign",
                max_spend_usd=None, deliveries=[], limits=[]))
            sid, did = sc["scope_id"], f"row_{i}"
            common = dict(delivery_id=did, reported_on=when, settles_on=when, window_days=None,
                          measurement_definition="Uploaded settled aggregate")
            sc["limits"].append(dict(limit_id=f"cap_{i}", ad_id=ad, scope_id=sid, effective_on=when,
                reported_on=when, reason="", max_spend_usd=cap, remaining_capacity=None))
            sc["deliveries"].append(dict(delivery_id=did, scope_id=sid, ad_id=ad, delivery_date=when,
                spend_usd=spend, ad_source="campaign", brand=brand, media=[], ad_copy="", cta="",
                video_segment_metrics=[], ab_tests=[],
                outcome_reports=[dict(**common, report_id=f"outcome_{i}", stage="outcome", event=event, count=count)],
                secondary_reports=[dict(**common, report_id=f"audit_{i}", metric=metric, numerator=n, denominator=den)]))
        except ValueError as exc:
            raise ValueError(f"Row {i}. {exc}") from None
    if not scopes:
        raise ValueError("Add at least one ad to the CSV.")
    req.update(as_of=cutoff, decision_deadline=cutoff)
    note = "" if ceiling is None else f" A cost per outcome above {currency} {ceiling} or no outcomes sets the placement cap to zero."
    return dict(request=req, brief=f"{brand} · {event}. Each row is a settled placement. Spend is divisible up to its cap."+note,
                scopes=list(scopes.values()))


class Scenario:
    def __init__(self, evidence):
        self.evidence = evidence
        req = evidence["request"]
        self.requests = {req["case_id"]: req}

    def retrieve(self, key, *, peers=False):
        return self.evidence


def scenario_settings(message, settings, regions, ads):
    q = re.sub(r"(?<=\d),(?=\d{3}\b)", "", message.casefold())
    if re.search(r"\b(roi|roas|cpc|ctr|cpm|profit margin|forecast|predict|tomorrow|yesterday)\b", q):
        raise ValueError("That metric or time window is outside this analysis. Try comparing ads on the campaign goal.")
    if re.search(r"\b(reset|original|start over)\b", q):
        return {}
    if re.search(r"[-−]\s*\$?\d|\$\s*-|[€£₹]|\b(inr|eur|gbp)\b", q):
        raise ValueError("Use a nonnegative USD budget and a percentage from 0 to 100.")
    updates = settings.copy()
    amounts = re.findall(r"(?:\$\s*|usd\s*|budget(?:\s+(?:is|of|to|at))?\s+|(?:make it|how about|what about|spend)\s+)(\d+(?:\.\d+)?)(?!\d|\.\d|\s*%|[a-z])", q)
    percents = re.findall(r"(\d+(?:\.\d+)?)\s*%", q)
    if re.search(r"\$\s*\d+[a-z]|\d,\d|\bby\s+\$|\d+\.\d{3,}", q):
        raise ValueError("Use an absolute USD amount with up to two decimal places, for example $1200.")
    if len(amounts) > 1 or len(percents) > 1:
        raise ValueError("Try one total budget and one percentage limit per message.")
    if percents and re.search(r"\b(budget|spend)\b.*\bby\b|\bby\s+\d+.*%", q):
        raise ValueError("Give the new total budget in USD or an absolute metric limit.")
    for field, found, cap in (("budget", amounts, 100000000), ("limit", percents, 100)):
        value = found[0] if found else None
        if value is not None:
            updates[field] = numeric(value, field, cap)
    for field, options in (("region", regions), ("ad", ads)):
        matches = [v for v in options if re.search(r"(?<!\w)" + re.escape(v.casefold()) + r"(?!\w)", q)]
        if field == "region" and re.search(r"\ball (regions|markets)\b", q):
            updates.pop("region", None)
        elif matches and (field == "region" or len(matches) == 1):
            if len(matches) > 1:
                raise ValueError("Choose one region or say all regions.")
            updates[field] = matches[0]
    if re.search(r"\bad_\d+\b", q) and any(x not in ads for x in re.findall(r"\bad_\d+\b", q)):
        raise ValueError("That ad is outside the selected brief. Choose a different campaign.")
    return updates


class Workspace:
    def __init__(self, store):
        self.store = store
        self.index = CreativeIndex(store.root)
        with (store.root / "marketing_requests.csv").open(encoding="utf-8-sig", newline="") as f:
            self.cases = {}
            for r in csv.DictReader(f):
                brief = store.briefs[r["campaign_id"]]
                title = brief.splitlines()[0].strip("# ")
                product = brief.partition("## What the campaign is about")[2].strip().split("\n\n")[0]
                regions = store._rows("SELECT DISTINCT region FROM case_scopes WHERE case_id=? AND eligible=1",
                                      r["case_id"])
                self.cases[r["case_id"]] = dict(id=r["case_id"], campaign=r["campaign_id"], brand=title.split(" · ")[0],
                    title=title, product=product, question=r["question"], budget=r["budget_usd"], date=r["as_of"],
                    regions=[r["region"] for r in regions if r["region"]])

    def ask(self, body, emit=lambda event: None):
        key = body.get("id")
        if key == "custom":
            evidence = upload(body.get("upload"))
            brand = label(body["upload"]["name"], "campaign name")
            title = brand
        elif isinstance(key, str) and key in self.cases:
            from harness import routing
            evidence = self.store.retrieve(key, peers=routing(self.store.requests[key])["peers"])
            brand, title = self.cases[key]["brand"], self.cases[key]["title"]
        else:
            raise ValueError("Choose an existing campaign or import a CSV.")
        req = evidence["request"]
        message = body.get("message", "")
        if not isinstance(message, str) or not 0 < len(message.strip()) <= 900:
            raise ValueError("Enter a question of up to 900 characters.")
        currency = body["upload"].get("currency", "USD") if key == "custom" else "USD"
        user_message = message
        if currency == "INR":
            req["currency"] = currency
            if re.search(r"\$|\busd\b",message,re.I):
                raise ValueError("Use only INR for this campaign.")
            message = re.sub(r"\u20b9|\binr\b","$",message,flags=re.I)
            message = re.sub(r"(\d+(?:\.\d+)?)\s*(lakh|crore)s?\b",
                             lambda m:format(Decimal(m[1])*(100000 if m[2].lower()=="lakh" else 10000000),"f"),
                             message, flags=re.I)
            message = re.sub(r"(?<=\d),(?=\d{2},\d)", "",message)
        regions = sorted({s["region"] for s in evidence["scopes"] if s["fundable_scope"] and s["region"]})
        ads = sorted({d["ad_id"] for s in evidence["scopes"] if s["fundable_scope"] for d in s["deliveries"]})
        prior = body.get("settings", {})
        if not isinstance(prior, dict):
            raise ValueError("Invalid scenario settings.")
        settings = {k:numeric(prior[k], k, cap) for k,cap in (("budget",100000000),("limit",100)) if k in prior}
        for field, options in (("region", regions), ("ad", ads)):
            if prior.get(field) in options:
                settings[field] = prior[field]
        for other in {c["brand"] for c in self.cases.values()} - {brand}:
            if key == "custom":
                break
            if len(other) > 2 and re.search(r"(?<!\w)"+re.escape(other)+r"(?!\w)", message, re.I):
                raise ValueError("Start a new chat to change campaigns. This one uses " + brand + ".")
        for sc in evidence["scopes"]:
            region = sc["region"]
            if region and region not in regions and region.lower() in message.lower():
                raise ValueError(f"{region} is outside this brief's eligible markets. Choose another brief.")
        try:
            settings = scenario_settings(message, settings, regions, ads)
        except ValueError as exc:
            if currency == "INR":
                raise ValueError(str(exc).replace("USD", "INR").replace("$", "₹")) from None
            raise
        for market in re.findall(r"\bin ([a-z][a-z -]{1,40}?)(?=[?.,!]|$| and | with | for | at )", message, re.I):
            if not any(market.casefold() == r.casefold() for r in regions) and market.casefold() not in (
                    "this campaign", "the campaign", "this market", "all markets", "all regions", "total", "usd"):
                raise ValueError("Choose an eligible market for this brief. Available markets include " + ", ".join(regions))
        if "limit" in settings and re.search(r"\b(above|at least|below|under|at most)\b", message, re.I):
            wants_max = bool(re.search(r"\b(below|under|at most)\b", message, re.I))
            if wants_max != (req["secondary_operator"] == "<="):
                raise ValueError("This scenario keeps the campaign's original limit direction. Change the percentage only.")
        if "budget" in settings:
            req["budget_usd"] = str(settings["budget"])
        if "limit" in settings:
            req["secondary_limit_pct"] = str(settings["limit"])
        if "region" in settings:
            if "two-market bundle" in req["question"].lower():
                raise ValueError("This brief requires the original pair of markets. Use all regions.")
            for sc in evidence["scopes"]:
                if sc["region"] != settings["region"]:
                    sc.update(eligible=0, fundable_scope=False)
        investigation = Investigation(Scenario(evidence), self.index, key)
        history = body.get("history", [])
        if not isinstance(history, list) or not all(isinstance(m, dict) for m in history):
            raise ValueError("Invalid conversation context.")
        memory = [{k:str(m.get(k, ""))[:320] for k in ("question", "answer", "settings")} for m in history[-3:]]
        activity = Activity(emit)
        preview = body.get("budget_preview") is True
        if preview:
            action = activity.start("rollout", {})
            tool = next(t for t in investigation.tools() if t.name == "rollout")
            outputs = {"rollout": tool.invoke({})}
            activity.end(action, "Calculated scenario allocation", outputs["rollout"])
            if investigation.state["signals"]["completed"]:
                comparison = activity.start("recorded_comparison", {})
                investigation.state.update(completed(investigation.state))
                activity.end(comparison, "Checked recorded comparisons")
            answer = "Scenario calculated from historical evidence. Review the allocation and guardrails before using it."
        else:
            answer, outputs = investigate(investigation, user_message, memory, activity)
        state = investigation.state
        rollout = outputs["rollout"]
        check = activity.start("validate", {}, "check")
        try:
            experiment = outputs.get("experiment", {})
            state.update(proposal=experiment.get("proposal") or {}, design_note=experiment.get("note") or "")
            state.update(assemble(state))
            state["row"]["rationale"] = answer
            validate(state)
            errors = []
            check_decision(evidence, state["row"], errors, self.index)
            if rollout["bookings"] != state["row"]["allocations_json"] or (
                    rollout["remaining_usd"] != state["row"]["unallocated_budget_usd"]):
                errors.append("Tool result differs from campaign plan")
            if errors:
                raise ValueError("Campaign verification failed. " + errors[0])
        except Exception:
            activity.end(check, "Allocation validation failed", status="failed")
            raise
        activity.end(check, "Budget, placement caps and eligibility checked")
        row = state["row"]
        scope = {s["scope_id"]:s for s in evidence["scopes"]}
        placements = []
        for m in row["decision_metrics_json"]:
            ad, sid = m["ad_variant_id"], m["scope"]["scope_id"]
            booked = sum(a["allocation_usd"] for a in rollout["bookings"]
                         if a["ad_variant_id"] == ad and a["scope"]["scope_id"] == sid)
            reason = next((c["reason"] for c in rollout["candidates"]
                           if c["scope_id"] == sid and c["ad_id"] == ad), "Projected booking")
            placements.append(dict(ad=ad, region=scope[sid]["region"], booked=booked,
                reason=reason, primary=m["primary"], secondary=m["secondary"],
                count=m.get("qualifying_outcomes"), scope=sid))
        funded = [p for p in placements if p["booked"]]
        decision = ", ".join(f'{p["ad"]} in {p["region"]} (\u0024{p["booked"]:,.2f})' for p in funded)
        headline = "Fund " + decision if funded else "Hold the full budget"
        conditions = f'{req["secondary_metric"].replace("_"," ")} {req["secondary_operator"]} {req["secondary_limit_pct"]}%'
        if key=="custom" and body["upload"].get("maxCost"):
            ceiling = Decimal(str(body["upload"]["maxCost"]))
            conditions += f" · Cost per outcome <= {currency} {ceiling}"
            for placement in placements:
                if placement["primary"]["unit"] == "USD" and (placement["primary"]["value"] is None or
                        Decimal(str(placement["primary"]["value"])) > ceiling):
                    placement["reason"] = "No qualifying outcomes or cost exceeds the campaign ceiling."
        media = next((m for sc in evidence["scopes"] if sc["fundable_scope"] for d in sc["deliveries"]
                      for m in d["media"] if d["ad_id"] in [p["ad"] for p in (funded or placements)]
                      and m.lower().endswith(".jpg")), None)
        if currency=="INR":
            def display(text):
                return re.sub(r"\bUSD\b","INR",text.replace("$","\u20b9"),flags=re.I)
            headline, answer = display(headline), display(answer)
            for ref in row["evidence_refs_json"]:
                ref["detail"] = display(ref["detail"])
        return dict(id=key, currency=currency, brand=brand, title=title, intent="agent", settings=settings, headline=headline,
            answer=answer, placements=placements, budget=float(req["budget_usd"]), remaining=rollout["remaining_usd"],
            condition=conditions, metric=req["secondary_metric"], limit=float(req["secondary_limit_pct"]),
            operator=req["secondary_operator"], objective=req["objective"], outcome=req["success_event"],
            date=req["as_of"], regions=regions, image=media, toolSteps=activity.steps, engine="Groq agent",
            evidence=row["evidence_refs_json"], comparisons=row["comparisons_json"], brief=evidence["brief"],
            performance=outputs.get("performance", []), question=req["question"], row=row,
            creative=row["creative_recommendations_json"], scenario=preview)
