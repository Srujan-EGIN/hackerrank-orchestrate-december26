"""Reconstruct recorded experiments from cutoff-filtered evidence."""
from collections import defaultdict
import re

from metrics import calculate


def summarize(metric):
    p, s = metric["primary"], metric["secondary"]
    primary = f"{p['value']} {p['unit']}" if p["value"] is not None else p["status"]
    rate = f"{s['value']}%" if s["value"] is not None else s["status"]
    verdict = {True: "pass", False: "fail", None: "unresolved"}[s["meets_limit"]]
    count = metric["qualifying_outcomes"]
    return (f"{metric['ad_variant_id']} ({', '.join(metric['delivery_ids'])}) spent "
            f"${metric['spend_usd']:.2f} with {count if count is not None else p['status']} outcomes, "
            f"{p['name']} {primary}, {s['name']} {rate} "
            f"({s['numerator'] if s['numerator'] is not None else '?'}/{s['denominator']}, {verdict})")


def differences(a, b, notes):
    changes = []
    language = re.search(r"Primary ad copy language from [^.]+", notes)
    if language:
        changes.append(language[0])
    elif a["ad_copy"] != b["ad_copy"]:
        changes.append("opening line" if "opening line" in notes or "caption adds" in notes
                       else "ad copy")
    if a["cta"] != b["cta"]:
        changes.append(f"CTA from {a['cta']} to {b['cta']}")
    if "cup composition and featured flavor" in notes:
        changes.extend(["flavor", "composition"])
    elif bool(a["media"]) != bool(b["media"]):
        changes.append("media attachment versus text only")
    elif a["media"] != b["media"]:
        changes.append("media asset")
    if "planned comparison changed" in notes:
        windows = []
        for d in (a, b):
            segments = d["video_segment_metrics"]
            if segments:
                windows.append((min(r["segment_start_ms"] for r in segments),
                                max(r["segment_end_ms"] for r in segments)))
        if len(windows) == 2 and windows[0] != windows[1]:
            changes.append("recorded video windows " + " versus ".join(
                f"{start}-{end} ms" for start, end in windows))
    if "destination was chosen" in notes:
        changes.append("destination")
    return changes or ["delivered presentation requires inspection"]


def analyze_comparisons(evidence, plan=None):
    req = evidence["request"]
    tests = defaultdict(lambda: defaultdict(list))
    for scope in evidence["scopes"]:
        if scope["case_id"] != req["case_id"]:
            continue
        for d in scope["deliveries"]:
            for record in d["ab_tests"]:
                if record["reported_on"] <= req["as_of"]:
                    tests[record["comparison_id"]][record["arm_id"]].append((scope, d, record))
    results = []
    for cid, groups in tests.items():
        arms = sorted(groups)
        if len(arms) != 2:
            raise ValueError(f"Incomplete comparison {cid}")
        records = [a for rows in groups.values() for _, _, a in rows]
        notes = " ".join(a["changed_element"] + " " + a["held_fixed"] for a in records)
        varied = differences(*(groups[arm][0][1] for arm in arms), notes)
        media_review = "planned comparison changed" in notes
        if media_review and plan:
            reviews = {r["delivery_id"]: r for r in plan.get("creative_reviews", [])}
            pair = [reviews.get(groups[arm][0][1]["delivery_id"]) for arm in arms]
            if all(pair):
                varied = [v for v in varied if "requires inspection" not in v]
                if len({tuple(f["detail"] for f in r["facts"]) for r in pair}) > 1:
                    varied.append(" versus ".join(
                        " ".join(f"{f['reference']} {f['detail']}" for f in r["facts"])
                        or "text only" for r in pair))
                if pair[0]["copy_language"] != pair[1]["copy_language"]:
                    varied.append("copy language " + " versus ".join(r["copy_language"] or "unknown"
                                                                     for r in pair))
                media_review = not varied
        controls = list(dict.fromkeys(sentence.strip(".") for a in records
                                      for sentence in a["held_fixed"].split(". ")
                                      if " ran on " not in sentence and "destination was chosen" not in sentence))
        detail, findings = {}, []
        refill = any("refill delivery" in a["assignment_method"].lower() for a in records)
        for arm in arms:
            rows = groups[arm]
            items = [calculate(req, sc, [d]) for sc, d, _ in rows]
            if len(rows) > 1 and not refill:
                items = [calculate(req, rows[0][0], [d for _, d, _ in rows])]
            detail[arm] = items
            findings.append(arm + " " + " / ".join(map(summarize, items)))
        control, treatment = [detail[arm][0] for arm in arms]
        p, t = control["primary"], treatment["primary"]
        target = treatment["secondary"]
        if refill:
            conclusion = ("Keep deliveries separate. " + records[0]["assignment_method"] +
                          " The refill used a different roster. "
                          "A causal opening-line claim requires a fresh disjoint randomized split.")
        elif p["status"] != "confirmed" or t["status"] != "confirmed":
            conclusion = "Wait for verified qualifying outcomes before claiming a winner."
        else:
            delta = treatment["qualifying_outcomes"] - control["qualifying_outcomes"]
            conclusion = f"Treatment minus control was {delta:+} qualifying outcomes."
            if target["meets_limit"] is False:
                conclusion += " Treatment fails the secondary limit."
            elif target["meets_limit"] is None:
                conclusion += " Treatment clearance requires an audit or a supported bound."
            if len(varied) > 1 or "planned comparison changed" in notes:
                conclusion += " Compare the complete variants. Individual effects are not isolated."
            else:
                conclusion += f" The comparison concerns {varied[0]} in this audience."
        if plan is not None:
            keys = {(sc["scope_id"], d["ad_id"]) for rows in groups.values() for sc, d, _ in rows}
            funded = [a["ad_variant_id"] for a in plan["allocations"]
                      if (a["scope"]["scope_id"], a["ad_variant_id"]) in keys]
            conclusion += " Rollout for these arms: " + (", ".join(funded) or "none") + "."
        results.append(dict(status="analyzed", comparison_id=cid, arms=arms, varied=varied,
                            held_fixed=controls, arm_metrics=detail,
                            requires_media_review=media_review,
                            audience_languages=sorted({sc["language"] for rows in groups.values()
                                                       for sc, _, _ in rows if sc["language"]}),
                            finding=". ".join(findings + [conclusion])))
    return results
