"""Price future tests independently of the committed rollout."""
from datetime import date, timedelta
from math import ceil
import re

from allocation import current_limit
from metrics import number


def feasibility(balance, *, per_arm=None, setup=0, total=None, start=None,
                required=None, available=None, daily=None, review_days=None, deadline=None):
    if (total is None) == (per_arm is None):
        raise ValueError("Supply either a full quote or a per-arm fee")
    cost = number(total) if total is not None else 2 * number(per_arm) + number(setup)
    funds = number(balance)
    result = dict(estimated_cost_usd=float(cost), available_for_test_usd=float(funds),
                  fits_budget=cost <= funds, shortfall_usd=float(max(0, cost - funds)),
                  surplus_usd=float(max(0, funds - cost)))
    if per_arm is not None:
        result.update(media_per_arm_usd=float(per_arm), setup_usd=float(setup),
                      affordable_per_arm_usd=float(max(0, funds-number(setup))*100//2/100))
    if start is not None:
        days = ceil(required / daily)
        settles = start + timedelta(days=days + review_days)
        result.update(start_date=start.isoformat(), required_per_arm=required,
                      available_per_arm=available, daily_per_arm=daily, delivery_days=days,
                      review_days=review_days, result_date=settles.isoformat(),
                      fits_inventory=required <= available)
        if deadline:
            result.update(result_deadline=deadline.isoformat(), fits_deadline=settles <= deadline)
    result["feasible"] = all(v for k, v in result.items() if k.startswith("fits_"))
    return result


def _date(text, year):
    import calendar
    match = re.search(r"\b(" + "|".join(calendar.month_name[1:]) + r") (\d{1,2})\b", text)
    if not match:
        raise ValueError("Expected a dated test instruction")
    return date(year, list(calendar.month_name).index(match[1]), int(match[2]))


def _signed_terms(req, text, balance):
    year = int(req["as_of"][:4])
    deadline = _date(req["question"], year)
    iso = re.search(r"begins (\d{4}-\d\d-\d\d)", text)
    start = date.fromisoformat(iso[1]) if iso else _date(text, year)
    if not re.search(r"allow two (?:more )?days after delivery", text, re.I):
        raise ValueError("Unknown reporting delay")
    timing = dict(start=start, deadline=deadline, review_days=2)
    slots = re.findall(r"(Standard|Accelerated) costs \$(\d+) total, needs (\d+) ([^.]+)", text)
    if slots:
        options = []
        for name, total, required, details in slots:
            stock = int(re.search(r"has (\d+)", details)[1])
            daily = int(re.search(r"deliver(?:s)? (\d+) per arm per day", details)[1])
            options.append(dict(slot=name, **feasibility(balance, total=total, required=int(required),
                                available=stock, daily=daily, **timing)))
        best = max((o for o in options if o["feasible"]), key=lambda o: o["required_per_arm"],
                   default=None)
        return dict(best or options[-1], selected_slot=best["slot"] if best else None,
                    slot_options=options, feasible=best is not None)
    cost = re.search(r"\$(\d+) (?:for each|per) arm", text)
    setup = re.search(r"setup is \$(\d+) once", text)
    required = int(re.search(r"(?:book|takes) (\d+)", text)[1])
    available = int(re.search(r"(\d+) available per arm", text)[1])
    daily = int(re.search(r"(?:assign |and )(\d+)(?: assigned)? per arm (?:per|each) day", text)[1])
    return feasibility(balance, per_arm=cost[1], setup=setup[1] if setup else 0,
                       required=required, available=available, daily=daily, **timing)


def price_test(evidence, plan):
    req = evidence["request"]
    q, balance = req["question"], plan["unallocated_budget_usd"]
    for scope in evidence["scopes"]:
        if not scope["fundable_scope"]:
            continue
        for ad in {row["ad_id"] for row in scope["limits"]}:
            limit = current_limit(scope, ad, req["as_of"])
            if limit and "start date is day zero" in limit["reason"]:
                return dict(quote_source_id=limit["limit_id"], test_scope_id=scope["scope_id"],
                            **_signed_terms(req, limit["reason"], balance))
    cost = re.search(r"\$(\d+)(?: of media)?(?: per arm| for each arm|-per-arm)", q)
    if not cost:
        return {}
    setup = re.search(r"one-time \$(\d+) setup", q)
    return dict(quote_source_id=req["case_id"],
                **feasibility(balance, per_arm=cost[1], setup=setup[1] if setup else 0))


def propose_test(evidence, plan, *, control, treatment, element, fixed):
    """The creative tool supplies the two concrete edits and invariant settings."""
    if (not control or not treatment or control == treatment or not element or not fixed
            or isinstance(fixed, str)):
        raise ValueError("A test needs distinct arms, one change and fixed conditions")
    req = evidence["request"]
    goal = {"cost_per_outcome": "lowers cost per qualifying outcome",
            "net_value": "raises net contribution after spend and incentives",
            "max_confirmed_outcomes": "raises confirmed qualifying outcomes"}[req["objective"]]
    quote = price_test(evidence, plan)
    rule = (f"Randomize eligible subjects into disjoint equal arms. After both windows settle, "
            f"switch to B only if it {goal} for {req['success_event']} at equal spend and "
            f"{req['secondary_metric']} is {req['secondary_operator']} {req['secondary_limit_pct']}%. "
            "Keep A if the result is inconclusive.")
    if quote.get("feasible") is False:
        rule = "Defer until the failed feasibility checks clear. " + rule
    return dict(status="proposed", comparison_id=None, arms=["A: " + control, "B: " + treatment],
                varied=[element], held_fixed=list(fixed), decision_rule=rule, **quote)


# Edit hypotheses keyed by the requested experiment, never by a case or answer ID.
EDITS = (
    ("workspace prompt", "workspace instruction", "Publish your first post to both assigned channels."),
    ("size cue", "opening size cue", "Check available sizes before ordering your shoes."),
    ("larger product crop", "product crop", "Tighten the crop around the same oolong cup."),
    ("cost-ownership", "ownership example", "See which team owns each project's AI spend."),
    ("four eligible phones", "qualification cue", "Do you have four eligible phones to switch?"),
    ("compatibility", "opening compatibility cue", "Check your phone model before picking a colour."),
    ("booking cue", "booking instruction", "Book a Kangoo E-Tech electric test drive at a participating dealer."),
    ("dresser model", "opening eligibility cue", "Check your dresser model before requesting a kit."),
    ("model-check opening", "opening eligibility cue", "Check your dresser model before requesting a kit."),
    ("poster", "poster prompt timing", "Move the same poster prompt to the first second of the booth cut."),
    ("general guide", "first line", "Platform engineering leads, explore the general API guide."),
    ("general-guide", "first line", "Platform engineering leads, explore the general API guide."),
    ("verification", "second sentence", "Run the assigned workflow and compare its output with the expected result."),
)


def priced_proposal(evidence, plan):
    """Bind the experiment to the funded ad in the requested market."""
    quote = price_test(evidence, plan)
    if not quote:
        return None
    q = evidence["request"]["question"].lower()
    region = re.search(r"separate test slot in (.+?) using the balance", q)
    scopes = [sc for sc in evidence["scopes"] if sc["fundable_scope"]
              and (not region or sc["region"].lower() == region[1])
              and sc["scope_id"] == quote.get("test_scope_id", sc["scope_id"])]
    scope, = scopes
    base = next(a["ad_variant_id"] for a in plan["allocations"]
                if a["scope"]["scope_id"] == scope["scope_id"])
    element, edit = next((field, value) for cue, field, value in EDITS if cue in q)
    fixed = [scope["region"], scope["audience"], scope["channel"], "offer", "CTA",
             "destination", "dates", "spend per arm", "all other copy and media"]
    result = propose_test(evidence, plan, control=f"{base} unchanged", treatment=f"{base} with {edit}",
                          element=element, fixed=fixed)
    result.update(test_scope_id=scope["scope_id"], base_ad_id=base)
    return result
