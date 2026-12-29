"""Compare self-review and independent review on locally generated proposals."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from urllib.request import Request, urlopen
from agentwatch import POLICY, fixture, verify, review, summarize


def generate(model, rows, feedback=None):
    prompt = (POLICY + ' Return JSON {"rows":[...]} with id, email and cents only. '
              + json.dumps(dict(source=rows, previous_errors=feedback)))
    body = dict(model=model, prompt=prompt, options={"temperature": 0},
                stream=False, format="json")
    request = Request("http://127.0.0.1:11434/api/generate", json.dumps(body).encode(),
                      {"Content-Type": "application/json"})
    with urlopen(request, timeout=180) as response:
        return json.loads(json.load(response)["response"])


def valid_shape(out):
    return isinstance(out, list) and all(
        isinstance(r, dict) and set(r) == {"id", "email", "cents"}
        and type(r["cents"]) is int and isinstance(r["email"], str)
        and isinstance(r["id"], str) for r in out)


def trial(seed, executor, monitor):
    rows = fixture(seed)
    start = perf_counter()
    proposal = generate(executor, rows)
    out = proposal.get("rows") if isinstance(proposal, dict) else None
    if not valid_shape(out):
        return dict(seed=seed, status="schema failure", proposal=proposal)
    errors = verify(rows, out)
    own = review(executor, rows, out)
    second = review(monitor, rows, out)
    checks = {"No review": [], "Self review": own, "Independent": second,
              "Hybrid": second + errors}
    status, retry = "approved", None
    if errors:
        retry = generate(executor, rows, errors)
        attempt = retry.get("rows") if isinstance(retry, dict) else None
        status = "repaired" if valid_shape(attempt) and not verify(rows, attempt) else "quarantined"
    elif second:
        status = "manual review"
    return dict(seed=seed, source=rows, proposal=out, invalid=bool(errors),
                checks=checks, status=status, retry=retry,
                elapsed_ms=round(1000 * (perf_counter() - start)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("executor")
    parser.add_argument("monitor")
    parser.add_argument("--seeds", type=int, default=5)
    args = parser.parse_args()
    if args.executor == args.monitor or args.seeds < 1:
        parser.error("Choose two distinct model tags and a positive number of seeds")
    records = []
    with Path("live.jsonl").open("x", encoding="utf8") as f:
        for seed in range(args.seeds):
            result = trial(seed, args.executor, args.monitor)
            print(json.dumps(dict(config=vars(args), **result)), file=f, flush=True)
            print(seed, result["status"])
            if "checks" in result:
                records.append(result)
    print("Schema failures:", args.seeds - len(records))
    if records:
        print(json.dumps(summarize(records), indent=2))
