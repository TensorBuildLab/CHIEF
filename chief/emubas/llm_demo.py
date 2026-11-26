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
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from env import Episode, evaluate_group  # noqa: E402


def chat(base_url, model, messages, tools, temperature, api_key, timeout=3600, chat_kwargs=None):
    messages = [{k: v for k, v in m.items() if not k.startswith("_")} for m in messages]   # private fields stay local
    body = {"model": model, "messages": messages, "tools": tools, "tool_choice": "auto", "temperature": temperature,
            "max_tokens": 8000}
    if chat_kwargs:
        body["chat_template_kwargs"] = chat_kwargs
    req = urllib.request.Request(base_url.rstrip("/") + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode())
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code}: {e.read().decode()[:1000]}") from None
        except (TimeoutError, OSError):
            if attempt == 2:
                raise
            time.sleep(10)


def compact(out):
    """Shorter tool output: {"values": {p: {"value": v, "stale": false}}} -> {p: v}; drop default fields."""
    try:
        d = json.loads(out)
    except (ValueError, TypeError):
        return out
    if isinstance(d, dict) and isinstance(d.get("values"), dict):
        vals = {}
        for p, v in d["values"].items():
            if isinstance(v, dict) and set(v) <= {"value", "stale", "unit"}:
                vals[p] = v.get("value") if not v.get("stale") else [v.get("value"), "stale"]
            else:
                vals[p] = v
        d["values"] = vals
    return json.dumps(d, separators=(",", ":"), ensure_ascii=False)


def trim_history(msgs, budget_chars=60000, keep_last=6, short=300):
    """Keep the context bounded: older tool results are cut to `short` chars once the transcript is too long."""
    if sum(len(str(m.get("content", ""))) for m in msgs) <= budget_chars:
        return
    tool_idx = [i for i, m in enumerate(msgs) if m["role"] == "tool"]
    for i in tool_idx[:-keep_last]:
        c = msgs[i]["content"]
        if len(c) > short:
            msgs[i]["content"] = c[:short] + " ...(older result truncated; call the tool again if needed)"


def anthropic_client(args):
    import anthropic
    sys.path.insert(0, str(HERE.parent.parent))
    from chief.eval.run import anthropic_key
    return anthropic.Anthropic(api_key=anthropic_key(), max_retries=4, timeout=1800)


def run_rollout_anthropic(ep, args, k):
    """Same episode protocol with Claude tool use. The full history is kept (no trimming), so the cached prefix
    and the model's thinking blocks stay valid; assistant content is passed back unchanged."""
    client = args._anthropic
    r = ep.new_rollout()
    tools = [{"name": t["function"]["name"], "description": t["function"].get("description", ""),
              "input_schema": t["function"].get("parameters") or {"type": "object", "properties": {}}}
             for t in r.tools]
    msgs = [{"role": "user", "content": ep.initial_message()}]
    log = [{"role": "system", "content": ep.system_prompt()}, {"role": "user", "content": ep.initial_message()}]
    usage = dict(input=0, output=0, cache_read=0)
    for turn in range(args.max_turns):
        kw = dict(model=args.model, max_tokens=16000, system=ep.system_prompt(), tools=tools, messages=msgs,
                  cache_control={"type": "ephemeral"})
        if args.effort:
            kw["output_config"] = {"effort": args.effort}
        resp = client.messages.create(**kw)
        usage["input"] += resp.usage.input_tokens; usage["output"] += resp.usage.output_tokens
        usage["cache_read"] += getattr(resp.usage, "cache_read_input_tokens", 0) or 0
        msgs.append({"role": "assistant", "content": resp.content})
        text = "".join(getattr(c, "text", "") for c in resp.content if c.type == "text")
        calls = [c for c in resp.content if c.type == "tool_use"]
        log.append({"role": "assistant", "content": text,
                    "tool_calls": [{"id": c.id, "function": {"name": c.name, "arguments": json.dumps(c.input)}}
                                   for c in calls]})
        if resp.stop_reason == "refusal":
            log.append({"role": "note", "content": "refusal"}); break
        if not calls:
            if r.finished:
                break
            msgs.append({"role": "user", "content": "Please continue using the tools; call finish when you are done."})
            continue
        results = []
        for c in calls:
            out = compact(r.call(c.name, c.input or {}))
            if len(out) > args.max_tool_chars:
                out = out[:args.max_tool_chars] + " ...(truncated)"
            results.append({"type": "tool_result", "tool_use_id": c.id, "content": out})
            log.append({"role": "tool", "tool_call_id": c.id, "content": out})
            print(f"[rollout {k} turn {turn}] {c.name}({json.dumps(c.input)[:120]}) -> {out[:160]}")
        msgs.append({"role": "user", "content": results})
        if r.finished:
            break
    if not r.finished:
        r.call("finish", {})
    log.append({"role": "usage", "content": usage})
    return r, log


def run_rollout(ep, args, k):
    if args.backend == "anthropic":
        return run_rollout_anthropic(ep, args, k)
    r = ep.new_rollout()
    msgs = [{"role": "system", "content": ep.system_prompt()}, {"role": "user", "content": ep.initial_message()}]
    for turn in range(args.max_turns):
        trim_history(msgs)
        try:
            resp = chat(args.base_url, args.model, msgs, r.tools, args.temperature, args.api_key,
                        chat_kwargs=json.loads(args.chat_kwargs) if args.chat_kwargs else None)
        except RuntimeError as e:
            # context window exhausted: the episode ends with the actions taken so far (scored as is)
            if "maximum context length" not in str(e):
                raise
            msgs.append({"role": "context_exhausted", "content": str(e)[:200]})
            print(f"[rollout {k} turn {turn}] context exhausted; finishing")
            break
        m = resp["choices"][0]["message"]
        msg = {"role": "assistant", "content": m.get("content") or ""}
        rc = m.get("reasoning_content") or m.get("reasoning")
        if rc:
            msg["_reasoning"] = rc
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
            out = compact(r.call(fn["name"], fn.get("arguments") or "{}"))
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
    ap.add_argument("--backend", choices=["openai", "anthropic"], default="openai")
    ap.add_argument("--effort", default=None, help="Claude output_config.effort")
    ap.add_argument("--chat-kwargs", default=None, help="JSON chat_template_kwargs for the OpenAI backend")
    args = ap.parse_args()
    args._anthropic = anthropic_client(args) if args.backend == "anthropic" else None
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
