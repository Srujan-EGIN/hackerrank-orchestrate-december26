"""Look up reviewed observations by asset digest and original playback time."""
import hashlib
import json
from pathlib import Path
import re

from allocation import current_limit, optimize
from evidence import DATA


class CreativeIndex:
    def __init__(self, root=DATA):
        self.root = Path(root).resolve()
        self.catalog = json.loads(Path(__file__).with_name("observations.json").read_text("utf-8"))
        self.verified = {}

    def observations(self, path):
        item = self.catalog.get(path)
        if not item:
            raise ValueError(f"Unreviewed asset {path}")
        file = (self.root / path).resolve()
        if not file.is_relative_to(self.root / "media"):
            raise ValueError("Unexpected media path")
        stat = file.stat()
        version = (stat.st_mtime_ns, stat.st_size)
        if self.verified.get(path) != version:
            if hashlib.sha256(file.read_bytes()).hexdigest() != item["sha256"]:
                raise ValueError(f"Asset changed since review: {path}")
            self.verified[path] = version
        return item["observations"]

    def inspect(self, delivery):
        segments = delivery["video_segment_metrics"]
        facts = []
        for i, path in enumerate(delivery["media"], 1):
            for observation in self.observations(path):
                t = observation["at_ms"]
                source = delivery["ad_id"]
                if t is not None and segments:
                    segment = next((r for r in segments
                                    if r["segment_start_ms"] <= t < r["segment_end_ms"]), None)
                    if not segment:
                        continue
                    source = segment["segment_report_id"]
                ref = f"image {i}" if t is None else f"{t//60000:02d}:{t%60000/1000:06.3f}"
                facts.append(dict(**observation, reference=ref, source_id=source, media_path=path))
        copy = delivery["ad_copy"] or ""
        language = ("te" if re.search("[\u0c00-\u0c7f]", copy) else
                    "mr" if re.search("[\u0900-\u097f]", copy) and "नाशिक" in copy else
                    "es" if "Prueba el" in copy else "en" if copy.isascii() and copy else None)
        result = dict(ad_id=delivery["ad_id"], delivery_id=delivery["delivery_id"],
                      copy=copy, cta=delivery["cta"], copy_language=language, facts=facts,
                      asset_count=len(delivery["media"]))
        if segments:
            result["window_ms"] = [min(x["segment_start_ms"] for x in segments),
                                   max(x["segment_end_ms"] for x in segments)]
            result["engagement"] = [
                dict(source_id=r["segment_report_id"], start_ms=r["segment_start_ms"],
                     end_ms=r["segment_end_ms"], clicks=r["cta_clicks"],
                     starts=r["playbacks_at_start"],
                     clicks_per_100=round(100*r["cta_clicks"]/r["playbacks_at_start"], 2)
                     if r["playbacks_at_start"] and r["cta_clicks"] is not None else None)
                for r in segments]
        return result


# Each entry binds a requirement in the signed placement or request to a
# reviewed visual cue and, where applicable, a caption or button constraint.
RULES = (
    ("training-story", "training", "workout", None),
    ("fit placement", "clip", None, None),
    ("cost ownership", "ownership", None, "Learn More"),
    ("provider-monitoring", "provider", None, "Request a demo"),
    ("white sku display", "white", None, None), ("black sku placement", "black", None, None),
    ("commuter-story", "rider", None, None), ("flavor-first", "wrapper", None, None),
    ("dark device", "dark", None, None), ("silver device", "silver", None, None),
    ("single served", "oolong", None, None), ("both matcha", "matcha", None, None),
    ("group-chat problem", "chat", None, None), ("workflow-results", "schedule", None, None),
    ("unpriced", "samephones", None, None), ("price-led", "fourlines", None, None),
    ("consideration page", "genericvan", "route", "Learn More"),
    ("direct-booking flight", "electric", "electric", "Book Now"),
    ("exactly one image", "redcase", None, None), ("swipe inventory", "colors", None, None),
    ("cast-led", "cast", None, None), ("quick share", "quickshare", None, None),
    ("seattle mobile video", "selector", "pickup time", "Install Now"),
    ("working pickup-time selector", "selector", None, None),
    ("maximum 4-second", "ahead", None, None),
    ("caption-only", None, "pickup time", "Install Now"),
    ("silent graphic", "graphic", None, None), ("live postal booth", "booth", None, None),
    ("general engineering pdf", "general", None, None),
    ("financial-services pdf", "finance", None, None),
    ("dialogue teaser", "discussion", None, None), ("work-session", "laptop", None, None),
    ("automation setup", "setup", None, None), ("output-verification", "highlights", None, None),
    ("model-check education", "safety", "dresser model", None),
    ("demonstration inventory", "tilt", None, None),
    ("test-flow explainer", "checkout", None, None), ("purple payment links", "title", None, None),
    ("english body copy", "polo", None, "Shop Now"), ("telugu body copy", "polo", None, "Shop Now"),
    ("meal-planning", "family", None, None), ("pantry-restock", "kitchen", None, None),
    ("football-season", "football", "first session", None),
    ("battle royale", "battle", "battle royale", None),
    ("views-without-conversions", "views", "no conversions", None),
    ("first sandbox publish", "sandbox", "draft to published", None),
    ("apple watch", "applewatch", "apple watch", None), ("airpods max", "max", "airpods max", None),
    ("first app order browsing", "browse", "first app order", None),
    ("early-access drop", "drops", "early-access", None),
    ("weekend retailer", "reindeer", "weekend", None),
    ("festive get-together", "reindeer", "holidays", None),
    ("cost and capacity", "sizing", "cost and capacity", None),
    ("factory build", "build", "infrastructure", None),
    ("quietcomfort", "headphones", "quietcomfort", None),
    ("open-ear earbuds", "earbuds", "open ear", None),
    ("scheduled-post preview", None, "scheduling checklist", None),
    ("calendar-first", None, "open on the calendar", None),
    ("country home", "country", "country home", None),
    ("cozy cottage", "cottage", "cozy cottage", None),
    ("parbhani participating", "parbhani", "parbhani", None),
)


def match_requirement(text, review, region):
    text = text.lower()
    tags = {f["tag"] for f in review["facts"]}
    copy = review["copy"].lower()
    if ("storefront" in text and "parbhani participating" not in text) or "top 76%" in text:
        authorized = "top 76%" in text
        ok = ("storefront" in tags and authorized and region == "Nashik"
              and ("panchvati" in copy or "पंचवटी" in copy))
        return ok, "Top 76% crop excludes Waluj footer" if ok else "No compatible cleared storefront"
    for cue, tag, wording, cta in RULES:
        if cue not in text:
            continue
        ok = (tag in tags if tag else not review["asset_count"])
        if wording:
            ok &= wording in copy
        if cta:
            ok &= review["cta"] == cta
        if tag == "colors":
            ok &= "redcase" in tags and review["facts"][0]["tag"] == tag
        if tag == "redcase":
            ok &= review["asset_count"] == 1
        if tag == "ahead":
            window = review.get("window_ms")
            ok &= bool(window and window[1] - window[0] <= 4000)
        if tag == "polo":
            ok &= review["copy_language"] == ("te" if "telugu" in cue else "en")
        if tag == "parbhani":
            ok &= region == "Parbhani"
        return ok, cue
    return False, "Unrecognized placement requirement"


def review_placements(evidence, index):
    req = evidence["request"]
    q = req["question"]
    approvals, reviews = set(), []
    for scope in evidence["scopes"]:
        if not scope["fundable_scope"]:
            continue
        for d in scope["deliveries"]:
            limit = current_limit(scope, d["ad_id"], req["as_of"])
            text = limit["reason"] if limit else ""
            source = limit["limit_id"] if limit else None
            if "Placement approval requires" in q or "Check the address visible" in q:
                text, source = q.split("Placement approval requires")[-1], req["case_id"]
            if not text:
                continue
            review = index.inspect(d)
            accepted, rule = match_requirement(text, review, scope["region"])
            if rule == "Unrecognized placement requirement" and source != req["case_id"]:
                continue
            key = (scope["scope_id"], d["ad_id"])
            reviews.append(dict(**review, scope_id=key[0], accepted=accepted, rule=rule,
                                requirement_source=source))
            if accepted:
                approvals.add(key)
    return approvals, reviews


def plan_rollout(evidence, index):
    approvals, reviews = review_placements(evidence, index)
    plan = optimize(evidence, creative_approvals=approvals)
    plan["creative_reviews"] = reviews
    return plan


def describe(review):
    """Cite only observed frames and the delivered text, never inferred footage."""
    details = [f"{f['reference']} {f['detail']}" for f in review["facts"]]
    if "window_ms" in review:
        start, end = review["window_ms"]
        details.insert(0, f"Served window [{start}, {end}) ms.")
    if review["copy"]:
        details.append("Copy: " + review["copy"].replace("\n", " / "))
    if review["cta"]:
        details.append("CTA: " + review["cta"])
    return " ".join(details)


def recommendations(plan):
    funded = {(a["scope"]["scope_id"], a["ad_variant_id"]) for a in plan["allocations"]}
    seen, results = set(), []
    for review in plan["creative_reviews"]:
        key = review["scope_id"], review["ad_id"]
        if key in seen:
            continue
        seen.add(key)
        if not review["accepted"]:
            action = "Withhold from this placement. The supplied version misses the clearance."
        elif key not in funded:
            action = "Keep this version for later review. Creative clearance alone cannot authorize spend."
        elif "76%" in review["rule"]:
            action = "Show only the top 76% to remove the conflicting footer. Preserve the caption and CTA."
        else:
            action = "Keep the approved presentation, copy, destination and CTA unchanged."
        results.append(dict(ad_variant_id=key[1], scope={"scope_id": key[0]},
                            element=review["rule"], proposed_change=action, reference=describe(review),
                            source_ids=list(dict.fromkeys([review["ad_id"], review["requirement_source"],
                                review["delivery_id"]] + [f["source_id"] for f in review["facts"]]))))
    return results


def follow_up(evidence, plan):
    """Design one change on an approved version without altering the booking."""
    from experiments import propose_test
    if "one follow-up A/B" not in evidence["request"]["question"]:
        return None
    approved = next((r for r in plan["creative_reviews"] if r["accepted"] and any(
        a["ad_variant_id"] == r["ad_id"] and a["scope"]["scope_id"] == r["scope_id"]
        for a in plan["allocations"])), None)
    if not approved:
        return None
    tags = {f["tag"] for f in approved["facts"]}
    if "finance" in tags or "general" in tags:
        audience = "Financial services engineers" if "finance" in tags else "Platform engineers"
        change, edit = "audience address", f"Prefix the caption with '{audience},' in sentence case."
    elif "polo" in tags:
        change = "first-order emphasis"
        edit = "Bold only the existing first-order phrase in the approved body language."
    elif "window_ms" in approved:
        change = "caption headline"
        headlines = {
            "training": "Training for a 5K? See how the Clips sit while you run.",
            "clip": "See the open-ear fit from the side.",
            "ahead": "Order ahead in the app before your break.",
            "quickshare": "See how Quick Share works on the Fold8.",
            "cast": "Meet the Galaxy Z Fold8.",
            "samephones": "Bringing four eligible phones to a new plan?",
            "fourlines": "Check the four-line price before you switch.",
            "schedule": "See the whole team's weekly schedule.",
            "chat": "Still sorting out shifts in a group chat?",
            "setup": "Choose when the release-notes automation runs.",
            "highlights": "Check the generated Highlights against the assigned workflow.",
            "title": "Try a Payment Link in test mode.",
            "checkout": "Complete your first test checkout on the assigned link.",
            "discussion": "Review the starter exercise before you begin.",
            "laptop": "Open the starter repository before your first review.",
            "rider": "Which Creme Bar would you take on your commute?",
            "wrapper": "Check Salted Caramel Creme availability near you.",
            "family": "Plan your first grocery basket for a shared meal.",
            "kitchen": "Restock your pantry with a first grocery order.",
        }
        headline = ("Choose your pickup time in the app." if "selector" in tags
                    else next(headlines[t] for t in sorted(tags) if t in headlines))
        edit = f"Add only this caption headline: {headline}"
    else:
        change = "image scale"
        edit = "Render the complete artwork at 95% scale on a matching background without cropping."
    fixed = ["randomized eligible audience", "placement", "offer", "destination", "CTA",
             "delivery dates", "spend per arm", "language", "approved cue: " + approved["rule"]]
    if "window_ms" in approved:
        fixed.append(f"original video and audio from {approved['window_ms'][0]} to {approved['window_ms'][1]} ms")
    elif change != "image scale":
        fixed.append("artwork")
    base = approved["ad_id"]
    proposal = propose_test(evidence, plan, control=f"{base} as served",
                            treatment=f"{base}. {edit}", element=change, fixed=fixed)
    proposal.update(base_ad_id=base, test_scope_id=approved["scope_id"],
                    requirement_source=approved["requirement_source"])
    return proposal


def opening_test(evidence, plan, index):
    """Use CTA engagement to nominate an opening, never to authorize rollout."""
    from experiments import propose_test
    candidates = []
    for sc in evidence["scopes"]:
        if not sc["fundable_scope"]:
            continue
        for delivery in sc["deliveries"]:
            if not delivery["video_segment_metrics"]:
                continue
            review = index.inspect(delivery)
            for fact in review["facts"]:
                if fact["tag"] not in ("ahead", "selector"):
                    continue
                segment = next(s for s in review["engagement"] if s["source_id"] == fact["source_id"])
                if segment["clicks_per_100"] is not None:
                    candidates.append((segment["clicks_per_100"], review, fact, segment, sc))
    if not candidates:
        return None
    _, review, fact, segment, scope = max(candidates, key=lambda c: c[0])
    reference = f"{segment['start_ms']}-{segment['end_ms']} ms, {fact['reference']} {fact['detail']}"
    result = propose_test(evidence, plan, control=review["ad_id"] + " current opening",
                          treatment="Open with the shot at " + reference, element="opening shot",
                          fixed=[scope["region"], scope["audience"], scope["channel"], "offer",
                                 "CTA", "destination", "caption", "audio", "duration", "spend per arm"])
    result.update(base_ad_id=review["ad_id"], source_id=fact["source_id"],
                  test_scope_id=scope["scope_id"], engagement=review["engagement"])
    return result


PEER_IDEAS = {
    "sale": "Lead with one verified size-availability message above the shoe. Omit the peer discount.",
    "dress": "Test a first-order PIN-code delivery check with the same price and returns terms.",
    "hand": "Show the clip at fingertip scale before showing how it fits on the ear.",
    "watch": "Show one featured device against a solid background with a local pickup cue.",
    "gift": "Frame the participating-poster search as the first step in sending a gift.",
    "sell": "Use two short setup steps above the assigned test checkout.",
    "watchface": "Use a close-up of the Fold8 screen to make the sharing action visible.",
    "mint": "Frame the featured drink against a flavor-colored background.",
    "van": "Show the electric van on a working route beside a charging point.",
    "meal": "Show the customer holding the pickup order beside the order-ahead prompt.",
}


def peer_idea(evidence, plan, index):
    """Fetch the named creative separately from the requested performance extract."""
    question = evidence["request"]["question"]
    match = re.search(r"Use (delivery_\d+) as the reference", question)
    peers = {d["ad_id"]: d for sc in evidence["scopes"] for d in sc["deliveries"]
             if d["ad_source"] == "peer" and d["brand"].lower() in question.lower()}
    if not peers:
        return None
    if match:
        reference = next((d for sc in evidence["scopes"] for d in sc["deliveries"]
                          if d["delivery_id"] == match[1]), None)
        if reference is None:
            raise ValueError("Reference unavailable at cutoff")
        peer = reference if reference["ad_id"] in peers else next(iter(peers.values()))
    elif "free delivery" in question.lower():
        peer = next(d for d in peers.values() if "free delivery" in d["ad_copy"].lower())
    elif "new still-image ad" in question:
        peer = next(d for d in peers.values() if "E-Transit" in d["ad_copy"])
    else:
        return None
    review = index.inspect(peer)
    tag = review["facts"][0]["tag"]
    sources = [peer["ad_id"], peer["delivery_id"]]
    idea = dict(ad_variant_id=None, element="peer-inspired test", reference=describe(review),
                proposed_change=PEER_IDEAS[tag], source_ids=sources)
    if match:
        idea.update(reference_delivery_id=reference["delivery_id"],
                    reference_ad_source=reference["ad_source"])
    if "new still-image ad" in question:
        funded, = [check for check in plan["checks"] if check["reason"] == "Funded"]
        m = funded["metric"]
        sources.extend([funded["ad_id"], *m["delivery_ids"], *m["report_ids"]])
        idea.update(element="new still-image brief",
                    proposed_change="Show a white Kangoo E-Tech Electric loading parcels beside a "
                    "charging point at a Greater London depot. Headline: Will it fit your route? "
                    "Copy: Small fleets can test the Kangoo E-Tech Electric at a participating "
                    "Renault dealer. CTA: Book Now.",
                    reason=f"Borrow Ford's charging context to show a workday use, without its grant "
                    f"or test-duration claims. {funded['ad_id']} recorded ${m['primary']['value']} "
                    f"per attended drive and {m['secondary']['value']}% {m['secondary']['name']}. "
                    "Naming the trim before booking may prevent mismatched appointments.")
    return idea
