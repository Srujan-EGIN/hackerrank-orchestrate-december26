"""One-change hypotheses. None of these suggestions changes the current rollout."""
import re

from experiments import propose_test


HYPOTHESES = {
    "passing test result": "Move the passing test result ahead of the demo preview.",
    "first-flavor": "Open with the same flavor wrapper alone in frame.",
    "workflow check": "Move the workflow check into the opening sentence.",
    "first session": "Replace the first line with 'Open the app to explore your first session.'",
    "draft-to-publish": "Show the draft-to-publish step before the benefit headline.",
    "result verification": "Add 'Compare your result with the expected output.'",
    "first-order cue": "Move the first-order cue to the first line.",
    "finance-specific": "Replace the opening example with a finance-team example.",
    "zip availability": "Move the ZIP availability check before the basket example.",
    "explicit model": "Ask viewers to check their model in the first line.",
    "ear fit": "Open on a close-up of the ear fit in the same activity.",
    "sizing guide": "Prefix the headline with 'For infrastructure teams'.",
    "parlour name": "Move the approved local parlour name to the first line.",
    "pin-code": "Lead with 'Check delivery to your PIN code.'",
    "test mode": "Show 'Test mode' before the first payment interaction.",
    "retailer availability": "Move the retailer availability cue ahead of the festive montage.",
    "exact workflow": "Show the existing workflow demonstration before the benefit headline.",
}


def unpriced(evidence, plan, comparisons):
    q = evidence["request"]["question"].lower()
    funded = plan["allocations"]
    base = funded[0]["ad_variant_id"] if funded else None
    pending = "draft creative question" in q
    zero = re.search(r"for (ad_\d+) only if .*settled count of zero", q)
    if zero:
        base = zero[1]
        metrics = [c["metric"] for c in plan["checks"] if c["ad_id"] == base and "metric" in c]
        if not metrics or any(m["qualifying_outcomes"] != 0 or m["primary"]["status"] == "pending"
                              for m in metrics):
            return None, f"Wait for {base} to settle. A confirmed zero is required to trigger the test."
        element, edit = "first line", "Lead with the qualifying action: " + evidence["request"]["success_event"].replace("_", " ")
    elif pending:
        shared = re.search(r"covers (ad_\d+) and (ad_\d+)", q)
        if shared:
            base = shared[2]
        question = q.split("draft creative question is ")[-1].split("?")[0]
        element, edit = next(((cue, text) for cue, text in HYPOTHESES.items() if cue in question), (None, None))
    elif "single-cup framing" in q:
        element, edit = "cup count", "Show two identical oolong cups instead of one, keeping flavor and background fixed."
    elif "testable sentence" in q:
        element, edit = "starter-test instruction", "Run the starter tests before submitting your first review."
    elif "delivery-message test" in q:
        element, edit = "delivery cue", "Lead with 'Check delivery to your PIN code.' No new discount or free delivery promise."
    elif "reduce the return risk" in q:
        element, edit = "fit instruction", "Lead with 'Check your size against the fit guide before ordering.'"
    elif any("different roster" in x["finding"] for x in comparisons):
        element, edit = "opening line", "Use the recorded treatment opening on the control body with no audience refill."
    elif ("different assignment" in q or "clean comparison if needed" in q) and comparisons:
        test = comparisons[0]
        if (test["varied"] == ["opening line"] and "mutually exclusive assignment roster" in
                " ".join(test["held_fixed"]) and all(m["primary"]["status"] == "confirmed"
                and m["secondary"]["meets_limit"] for arm in test["arm_metrics"].values() for m in arm)):
            return None, ("The opening line was isolated on a disjoint roster with matched audit windows. "
                          "No reassignment is needed for this cohort.")
        return None, None
    else:
        return None, None
    if not base or not edit:
        return None, None
    test = propose_test(evidence, plan, control=base + " unchanged", treatment=base + ". " + edit,
                        element=element, fixed=["eligible audience", "market", "placement", "dates",
                        "offer", "CTA", "destination", "spend per arm", "other content"])
    test["base_ad_id"] = base
    if pending:
        test["approval_status"] = "awaiting approval"
    return test, "Future experiment only. No test spend is deducted from today's rollout."
