"""Execute a batched model's tool plan with isolated LangChain tools per request."""
from agent import Investigation
from creative import CreativeIndex
from harness import assemble, design, validate

TOOLS = {"A": "recorded_comparison", "B": "check_reference",
         "C": "creative_details", "D": "experiment"}


class PlannedAgent:
    def __init__(self, store):
        self.store = store
        self.index = CreativeIndex(store.root)

    def run(self, case_id, *, letters, batch, trace):
        session = Investigation(self.store, self.index, case_id)
        state = session.state
        request = state["evidence"]["request"]
        tools = {tool.name: tool for tool in session.tools()}
        called = set()

        def emit(step, reason, output, **extra):
            trace(dict(case_id=case_id, step=step, reason=reason, output=output, **extra))

        def invoke(name, reason, **args):
            result = tools[name].invoke(args)
            called.add(name)
            emit(name, reason, result, arguments=args)
            return result

        if set(letters) - TOOLS.keys() or len(letters) != len(set(letters)):
            raise ValueError("Unrecognized or duplicate plan entry")
        emit("plan", "Select supplemental tools for this request",
             dict(batch=batch, letters=letters, question=request["question"], as_of=request["as_of"]))
        invoke("client_brief", "Required client context")
        for scope in state["evidence"]["scopes"]:
            if not scope["deliveries"]:
                emit("excluded", "No delivery evidence available by cutoff",
                     dict(scope_id=scope["scope_id"], eligible=bool(scope["eligible"])))
        invoke("performance", "Required evidence at cutoff")
        invoke("rollout", "Compute budget and eligibility independently of model suggestions")
        flags = state["signals"]
        routes = list(letters)
        for code, condition in (("A", flags["completed"]), ("B", flags["peers"]),
                                ("C", flags["opening"] or state["reviews"])):
            if condition and code not in routes:
                routes.append(code)
        for code in routes:
            reason = "Model selection" if code in letters else "Recovery from evidence requirements"
            name = TOOLS[code]
            if code == "C":
                ads = {d["ad_id"] for s in state["evidence"]["scopes"] for d in s["deliveries"]}
                for ad in sorted(ads):
                    invoke(name, reason, ad_id=ad)
            elif code == "B" and not flags["peers"]:
                emit("skipped", "No peer or reference in scope", name)
            else:
                invoke(name, reason)
        result = design(state, self.index)
        if result["proposal"] and "experiment" not in called:
            invoke("experiment", "Recovery from a conditional proposal")
        state.update(result)
        state.update(assemble(state))
        state.update(validate(state))
        emit("validated", "Assembled cited decision and checked budget", state["row"])
        return state
