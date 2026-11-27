"""Tokenise CHIEF training data for one model family (chat template of that model) into HF datasets on disk.

    python -m chief.train.prep cpt --model /srv/data1/liangzhang/models/Qwen3.5-4B --out data/chief/train/tok/qwen35/cpt
    python -m chief.train.prep sft --model ... --out data/chief/train/tok/qwen35/sft [--l5 results/l5/teacher-train]

SFT rows have `input_ids` and `assistant_masks` (1 = trained token). Formats:
- L2 grounded Q&A, L3 short solutions, L4 FDD answers: non-thinking turns (empty think block), answer only.
- L3 / L4 teacher reasoning traces (rejection-sampled, verified correct): thinking turns, reasoning + answer.
- L5 EmuBAS trajectories: multi-turn tool use; every assistant turn is trained (with its reasoning when stored).
L3/L4 prompts get the same final-line format instruction that the benchmark uses, so the answer format matches.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path

ROOT = "/srv/data1/liangzhang/open-model-exploration"
D = f"{ROOT}/data/chief"
sys.path.insert(0, ROOT)
from chief.eval.run import FMT, SYSTEM  # noqa: E402


def l4_suffix(task_type):
    return FMT["fdd_compare"] if task_type == "compare" else FMT["fdd_evidence"] if task_type == "evidence" \
        else FMT["fdd_letter"]


def l4_final_line(t):
    """Benchmark-format final line for a FDD training task (from its answer key)."""
    import ast
    k = t["answer_key"]
    if isinstance(k, str) and k[:1] in "[{":
        k = ast.literal_eval(k)
    if t["task_type"] == "compare":
        return f"Answer: {k['faulted_unit']}, {k['fault']}"
    if t["task_type"] == "evidence":
        return "Answer: " + ", ".join(k)
    return f"Answer: {k}"


class Renderer:
    def __init__(self, model):
        from transformers import AutoTokenizer
        self.tok = AutoTokenizer.from_pretrained(model)
        self.qwen = "qwen" in model.lower()

    def _t(self, msgs, gen, think, tools=None):
        kw = dict(tokenize=False, add_generation_prompt=gen, enable_thinking=think)
        if tools:
            kw["tools"] = tools
        return self.tok.apply_chat_template(msgs, **kw)

    def single(self, msgs, answer, reasoning=None):
        """msgs: system+user; returns (ids, mask) for one assistant turn."""
        think = reasoning is not None
        prompt = self._t(msgs, True, think)
        full = self._t(msgs + [dict(role="assistant", content=answer, reasoning_content=reasoning or "")], False, think)
        if not full.startswith(prompt):
            # templates that render the turn differently from the generation prompt: fall back to manual
            if not self.qwen:
                return None
            full = prompt + ((reasoning.strip() + "\n</think>\n\n") if think else "") + answer + "<|im_end|>\n"
        p = self.tok(prompt, add_special_tokens=False)["input_ids"]
        f = self.tok(full, add_special_tokens=False)["input_ids"]
        if f[:len(p)] != p:
            return None
        return f, [0] * len(p) + [1] * (len(f) - len(p))

    def turn(self, context, target, tools):
        """One assistant turn after a multi-turn context (tools rendered); mask = 1 on the target turn only."""
        prompt = self._t(context, True, True, tools)
        full = self._t(context + [target], False, True, tools)
        if not full.startswith(prompt):
            return None
        # tokenise the prompt and the continuation separately (as in generation, where the model continues from the
        # prompt's tokens); joint tokenisation can merge the newline after <think> with the reasoning's first token
        p = self.tok(prompt, add_special_tokens=False)["input_ids"]
        c = self.tok(full[len(prompt):], add_special_tokens=False)["input_ids"]
        return p + c, [0] * len(p) + [1] * len(c)

    def multi(self, msgs, tools):
        """Multi-turn conversation: mask = 1 on every assistant turn. Built from prefix renders."""
        ids, mask, prev = [], [], ""
        for i, m in enumerate(msgs):
            if m["role"] != "assistant":
                continue
            prefix = self._t(msgs[:i], True, True, tools)
            upto = self._t(msgs[:i + 1], False, True, tools)
            if not prefix.startswith(prev) or not upto.startswith(prefix):
                return None
            a = self.tok(prefix[len(prev):], add_special_tokens=False)["input_ids"]
            b = self.tok(upto[len(prefix):], add_special_tokens=False)["input_ids"]
            ids += a + b; mask += [0] * len(a) + [1] * len(b); prev = upto
        return ids, mask


def extra_rows(r: Renderer, paths):
    """Rows {messages (system+user), answer, reasoning} from RFT rounds; thinking turns."""
    for p in paths or []:
        for row in map(json.loads, open(p)):
            out = r.single(row["messages"], row["answer"], row.get("reasoning") or "")
            if out:
                yield dict(input_ids=out[0], assistant_masks=out[1], layer=f"rft_{row.get('task', 'x')}")


def sft_rows(r: Renderer, l5_dir=None, seed=0, base=True, l5_turns=6, l5_max_len=16384):
    rng = random.Random(seed)
    traced = {}
    for f in ("traces_calc", "traces_fdd"):
        p = f"{D}/gen/{f}.jsonl"
        if os.path.exists(p):
            for t in map(json.loads, open(p)):
                if t.get("kept"):
                    traced[t["id"]] = t["kept"]
    fdd = {t["id"]: t for t in map(json.loads, open(f"{D}/gen/fdd_train.jsonl"))}
    calc = {t["id"]: t for t in map(json.loads, open(f"{D}/gen/calc_train.jsonl"))}
    stats = {}

    def add(kind, out):
        stats[kind] = stats.get(kind, 0) + (out is not None)
        stats[kind + "_dropped"] = stats.get(kind + "_dropped", 0) + (out is None)
        return out

    for row in (map(json.loads, open(f"{D}/train/sft.jsonl")) if base else []):
        msgs = [m for m in row["messages"] if m["role"] != "assistant"]
        ans = [m for m in row["messages"] if m["role"] == "assistant"][-1]["content"]
        lay = row["layer"]
        if lay == "L2":
            out = add("L2", r.single(msgs, ans))
        elif lay == "L3":
            msgs[-1] = dict(msgs[-1], content=msgs[-1]["content"] + FMT["calc"])
            k = traced.get(row["id"])
            if k:
                out = add("L3_trace", r.single(msgs, k["answer"], k["reasoning"]))
            else:
                out = add("L3", r.single(msgs, ans))
        else:
            t = fdd.get(row["id"])
            if t is None:
                continue
            msgs[-1] = dict(msgs[-1], content=msgs[-1]["content"] + l4_suffix(t["task_type"]))
            k = traced.get(row["id"])
            if k:
                out = add("L4_trace", r.single(msgs, k["answer"], k["reasoning"]))
            else:
                out = add("L4", r.single(msgs, ans.rstrip() + "\n\n" + l4_final_line(t)))
        if out:
            yield dict(input_ids=out[0], assistant_masks=out[1], layer=lay)
    for l5 in (l5_dir or []):
        sys.path.insert(0, f"{ROOT}/chief/emubas")
        from env import openai_tools
        tools = openai_tools(True)
        for p in sorted(Path(l5).glob("*.json")):
            d = json.loads(p.read_text())
            if "rollouts" not in d:            # summary.json
                continue
            best = max(d["rollouts"], key=lambda x: x["reward"]["total"])
            # keep only clearly good behaviour: reference points on the 60-episode baseline set are oracle 3.56,
            # rule-based 0.45, do-nothing -1.05 (total reward); 1.0 is above every non-oracle baseline
            if best["reward"]["total"] < 1.0:
                stats["L5_rejected"] = stats.get("L5_rejected", 0) + 1
                continue
            msgs = []
            for m in best["messages"]:
                if m["role"] in ("system", "user", "tool"):
                    msgs.append({k: v for k, v in m.items() if k in ("role", "content", "tool_call_id")})
                elif m["role"] == "assistant":
                    mm = dict(role="assistant", content=m.get("content") or "")
                    if m.get("tool_calls"):
                        mm["tool_calls"] = [dict(id=tc.get("id"), type="function",
                                                 function=dict(name=tc["function"]["name"],
                                                               arguments=json.loads(tc["function"].get("arguments") or "{}")))
                                            for tc in m["tool_calls"]]
                    if m.get("_reasoning"):
                        mm["reasoning_content"] = m["_reasoning"]
                    msgs.append(mm)
            # one sample per chosen assistant turn: the context is the transcript up to that turn with earlier
            # assistant reasoning removed (llm_demo never sends reasoning back, so this is what the model saw);
            # the target is that turn with its reasoning. The last turns (diagnosis, work order, finish) are always
            # candidates; up to `l5_turns` turns per trajectory, each sample <= l5_max_len tokens.
            hist = [{k: v for k, v in m.items() if k != "reasoning_content"} for m in msgs]
            turns = [i for i, m in enumerate(msgs) if m["role"] == "assistant"]
            pick = set(turns[-2:]) | set(rng.sample(turns[:-2], min(len(turns[:-2]), l5_turns - 2)))
            n_ok = 0
            for i in sorted(pick):
                out = r.turn(hist[:i], msgs[i], tools)
                for keep, short in ((6, 300), (4, 200), (2, 150)):
                    # too long: cut older tool results harder (the rule llm_demo applies at inference, stricter)
                    if out is None or len(out[0]) <= l5_max_len:
                        break
                    ctx = [dict(m) for m in hist[:i]]
                    tix = [j for j, m in enumerate(ctx) if m["role"] == "tool"]
                    for j in tix[:-keep]:
                        if len(ctx[j]["content"]) > short:
                            ctx[j]["content"] = ctx[j]["content"][:short] + \
                                " ...(older result truncated; call the tool again if needed)"
                    out = r.turn(ctx, msgs[i], tools)
                    stats["L5_turn_retrimmed"] = stats.get("L5_turn_retrimmed", 0) + 1
                if out is None:
                    stats["L5_turn_render_fail"] = stats.get("L5_turn_render_fail", 0) + 1; continue
                if len(out[0]) > l5_max_len:
                    stats["L5_turn_too_long"] = stats.get("L5_turn_too_long", 0) + 1; continue
                n_ok += 1
                yield dict(input_ids=out[0], assistant_masks=out[1], layer="L5")
            stats["L5_turns"] = stats.get("L5_turns", 0) + n_ok
            stats["L5_traj_used"] = stats.get("L5_traj_used", 0) + (n_ok > 0)
    print(json.dumps(stats), flush=True)


def cpt_rows(r: Renderer, block=4096):
    eos = r.tok.eos_token_id
    buf = []
    for row in map(json.loads, open(f"{D}/train/cpt.jsonl")):
        buf += r.tok(row["text"], add_special_tokens=False)["input_ids"] + [eos]
        while len(buf) >= block:
            yield dict(input_ids=buf[:block]); buf = buf[block:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["cpt", "sft"]); ap.add_argument("--model", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--l5", nargs="*", default=None)
    ap.add_argument("--extra", nargs="*", default=None, help="RFT jsonl files")
    ap.add_argument("--no-base", action="store_true", help="only L5 / extra rows (not the base SFT mix)")
    ap.add_argument("--num-proc", type=int, default=1)
    a = ap.parse_args()
    from datasets import Dataset
    r = Renderer(a.model)
    def gen_sft():
        yield from sft_rows(r, a.l5, base=not a.no_base)
        yield from extra_rows(r, a.extra)
    gen = (lambda: cpt_rows(r)) if a.what == "cpt" else gen_sft
    ds = Dataset.from_generator(gen)
    ds.save_to_disk(a.out)
    n = sum(len(x) for x in ds["input_ids"])
    print(a.what, len(ds), "rows", n / 1e6, "M tokens ->", a.out)


if __name__ == "__main__":
    main()
