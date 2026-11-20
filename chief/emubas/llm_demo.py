"""Drive one CHIEF L5 episode with an OpenAI-compatible chat endpoint using tool calls.

    python llm_demo.py --episodes eps.jsonl --index 0 \
        --base-url http://127.0.0.1:8011/v1 --model deepseek-v4-flash --rollouts 2

The episode is simulated to t_d once; ``--rollouts`` independent conversations (run in parallel threads) query the
same paused episode, then all are evaluated together (fork from t_d, plus no-action and oracle-repair references).
Transcripts and rewards are written to --out (JSON). Only the standard library is needed (urllib).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from env import Episode, evaluate_group  # noqa: E402


def chat(base_url, model, messages, tools, temperature, api_key, timeout=600):
    body = {"model": model, "messages": messages, "tools": tools, "tool_choice": "auto", "temperature": temperature}
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def run_rollout(ep, args, k):
    r = ep.new_rollout()
    msgs = [{"role": "system", "content": ep.system_prompt()}, {"role": "user", "content": ep.initial_message()}]
    for turn in range(args.max_turns):
        resp = chat(args.base_url, args.model, msgs, r.tools, args.temperature, args.api_key)
        m = resp["choices"][0]["message"]
        msg = {"role": "assistant", "content": m.get("content") or ""}
        if m.get("tool_calls"):
            msg["tool_calls"] = m["tool_calls"]
        msgs.append(msg)
        if not m.get("tool_calls"):
            if r.finished:
                break
            msgs.append({"role": "user", "content": "Please continue using the tools; call finish when you are done."})
            continue
        for tc in m["tool_calls"]:
            fn = tc["function"]
            out = r.call(fn["name"], fn.get("arguments") or "{}")
            if len(out) > args.max_tool_chars:
                out = out[:args.max_tool_chars] + " ...(truncated)"
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "content": out})
            print(f"[rollout {k} turn {turn}] {fn['name']}({(fn.get('arguments') or '')[:120]}) -> {out[:160]}")
        if r.finished:
            break
    if not r.finished:
        r.call("finish", {})
    return r, msgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episodes", required=True, help="JSONL from tasks.py")
    ap.add_argument("--index", type=int, default=0)
    ap.add_argument("--id", default=None)
    ap.add_argument("--base-url", default="http://127.0.0.1:8011/v1")
    ap.add_argument("--model", default="deepseek-v4-flash")
    ap.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY", "EMPTY"))
    ap.add_argument("--rollouts", type=int, default=1)
    ap.add_argument("--temperature", type=float, default=0.7)
    ap.add_argument("--max-turns", type=int, default=30)
    ap.add_argument("--max-tool-chars", type=int, default=6000)
    ap.add_argument("--out", default="llm_demo_result.json")
    ap.add_argument("--allow-wait", action="store_true", help="offer the wait(minutes) tool (multi-step operation)")
    args = ap.parse_args()
    specs = [json.loads(x) for x in Path(args.episodes).read_text().splitlines() if x.strip()]
    spec = next(s for s in specs if s["id"] == args.id) if args.id else specs[args.index]
    print("episode", spec["id"], spec["building"], spec["t_decision"], "(label hidden from the model)")
    t0 = time.time()
    ep = Episode(spec, fork_concurrency=max(3, args.rollouts + 2), allow_wait=args.allow_wait)
    try:
        print(ep.initial_message(), f"\n[prefix simulated in {time.time() - t0:.0f} s]")
        with ThreadPoolExecutor(args.rollouts) as ex:
            res = list(ex.map(lambda k: run_rollout(ep, args, k), range(args.rollouts)))
        rewards = evaluate_group(ep, [r for r, _ in res])
        for k, rew in enumerate(rewards):
            print(f"rollout {k}: total={rew['total']:.2f} " + " ".join(
                f"{c}={rew[c]:.2f}" for c in ("diag_equipment", "diag_class", "evidence", "outcome", "energy", "safety",
                                              "economy", "work_order", "dangling", "protocol")))
        print("label:", spec["label"])
        Path(args.out).write_text(json.dumps({"spec": spec, "rollouts": [
            {"messages": m, "record": r.record(), "reward": {k: v for k, v in w.items()}}
            for (r, m), w in zip(res, rewards)]}, indent=1, default=str))
    finally:
        ep.close()


if __name__ == "__main__":
    main()
