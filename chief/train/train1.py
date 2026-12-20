"""Single-GPU full-parameter training (CPT or SFT) on pre-tokenised data from chief.train.prep.

    CUDA_VISIBLE_DEVICES=0 python -m chief.train.train1 --stage cpt \
        --model /srv/data1/liangzhang/models/Qwen3.5-4B --data data/chief/train/tok/qwen35/cpt \
        --out /srv/data1/liangzhang/ckpt/chief/qwen35-4b-cpt --lr 1e-5

Why this exists next to train.py (FSDP over 3 GPUs): the project may use one H100 only, and a 4.2 B-parameter model
with AdamW does not fit there in fp32 (weights + grads + two moments = 67 GB before activations). Two measured facts
(2026-12-03, Qwen3.5-4B, GPU 0) shape the design:

1. Plain bf16 weights with lr 1e-5 do not train properly: an update of ~1e-5 is below half a bf16 unit in the last
   place for |w| > ~0.004, so it rounds away. After 4 full-lr AdamW steps only 10.6 % of sampled weights had moved.
   -> KahanAdamW: weights, moments and a compensation buffer in bf16 (5 x 8.4 = 42 GB), update maths in fp32 per
   tensor. The buffer carries the part of each update that the bf16 weight could not absorb.
2. The 248k vocabulary makes logits the memory peak (8 x 4096 tokens: 30 GiB for the fp32 logits alone).
   -> logits are computed only at trained positions, in chunks, with the loss back-propagated chunk by chunk into
   the (detached) hidden states and then once through the body.

Batches are built by token budget from a fixed set of padded shapes (see make_batches), and an optimizer step is taken every
`--rows-step` rows, so the effective batch equals the 3-GPU plan (96 rows). CPT rows have only `input_ids` (all
tokens trained); SFT rows carry `assistant_masks` (1 = trained token). The run resumes from `<out>/_resume`.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import shutil
import time

import torch
import torch.nn.functional as F


class KahanAdamW:
    """AdamW for low-precision (bf16) parameters with Kahan-compensated weight updates."""

    def __init__(self, params, lr=1e-5, betas=(0.9, 0.95), eps=1e-8, weight_decay=0.0):
        self.params = [p for p in params if p.requires_grad]
        self.lr, self.betas, self.eps, self.wd, self.t = lr, betas, eps, weight_decay, 0
        self.m = [torch.zeros_like(p) for p in self.params]
        self.v = [torch.zeros_like(p) for p in self.params]
        self.c = [torch.zeros_like(p) for p in self.params]

    @torch.no_grad()
    def step(self, lr, grad_scale=1.0):
        self.t += 1
        b1, b2 = self.betas
        k1, k2 = 1 - b1 ** self.t, 1 - b2 ** self.t
        for p, m, v, c in zip(self.params, self.m, self.v, self.c):
            if p.grad is None:
                continue
            g = p.grad.float().mul_(grad_scale)
            m32 = m.float().mul_(b1).add_(g, alpha=1 - b1)
            v32 = v.float().mul_(b2).addcmul_(g, g, value=1 - b2)
            m.copy_(m32); v.copy_(v32)
            upd = m32.div_(k1).div_(v32.div_(k2).sqrt_().add_(self.eps)).mul_(-lr)
            del g, v32
            old = p.float()
            if self.wd:
                upd.add_(old, alpha=-lr * self.wd)
            upd.add_(c.float())                       # pending (previously rounded-away) part + new update
            p.copy_(old + upd)                        # rounds to the parameter dtype
            c.copy_(upd.sub_(p.float().sub_(old)))    # what the parameter did not absorb
            del upd, old

    def state_dict(self):
        return dict(t=self.t, m=self.m, v=self.v, c=self.c)

    def load_state_dict(self, s):
        self.t = s["t"]
        for k in "mvc":
            for a, b in zip(getattr(self, k), s[k]):
                a.copy_(b)


def lm_loss_backward(model, ids, attn, train_mask, chunk=4096):
    """Sum of token losses at trained positions, gradients accumulated into the model. Returns (loss_sum, n)."""
    h = model.model(input_ids=ids, attention_mask=attn).last_hidden_state      # [B, T, H]
    sel = train_mask[:, 1:].bool() & attn[:, 1:].bool()                         # position t predicts token t+1
    tgt = ids[:, 1:][sel]
    hd = h.detach().requires_grad_(True)
    hs = hd[:, :-1][sel]
    head = model.get_output_embeddings()
    total = 0.0
    for i in range(0, tgt.numel(), chunk):
        last = i + chunk >= tgt.numel()
        lg = head(hs[i:i + chunk]).float()
        loss = F.cross_entropy(lg, tgt[i:i + chunk], reduction="sum")
        loss.backward(retain_graph=not last)
        total += loss.item()
    if tgt.numel():
        h.backward(hd.grad)
    return total, tgt.numel()


BUCKETS = (96, 128, 160, 192, 224, 256, 320, 384, 512, 640, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8192, 10240,
           12288, 14336, 16384, 20480, 24576, 32768)


def make_batches(lengths, tok_batch, max_rows, seed):
    """Micro-batches (padded length, row indices) in shuffled order.

    Rows are padded to a fixed set of lengths with a fixed number of rows per length, because every new (rows,
    length) shape costs a one-off warm-up of seconds to tens of seconds on this model (measured 2026-12-03:
    1 x 12000 tokens 37 s the first time, 0.5 s afterwards); free-form shapes made SFT ~10x slower.
    """
    rng = random.Random(seed)
    by = {}
    for i, n in enumerate(lengths):
        by.setdefault(next(b for b in BUCKETS if b >= n), []).append(i)
    out = []
    for T, idx in sorted(by.items()):
        rng.shuffle(idx)
        B = max(1, min(max_rows, tok_batch // T))
        out += [(T, idx[s:s + B]) for s in range(0, len(idx), B)]
    rng.shuffle(out)
    return out


def lr_at(step, total, base, warm=0.03):
    w = max(1, int(total * warm))
    if step < w:
        return base * (step + 1) / w
    return base * 0.5 * (1 + math.cos(math.pi * (step - w) / max(1, total - w)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["cpt", "sft"], required=True)
    ap.add_argument("--model", required=True); ap.add_argument("--data", required=True, nargs="+")
    ap.add_argument("--out", required=True); ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--max-len", type=int, default=16384)
    ap.add_argument("--tok-batch", type=int, default=8192, help="padded tokens per micro-batch")
    ap.add_argument("--max-rows", type=int, default=64, help="rows per micro-batch at most")
    ap.add_argument("--rows-step", type=int, default=96, help="rows per optimizer step")
    ap.add_argument("--max-steps", type=int, default=-1); ap.add_argument("--save-steps", type=int, default=100)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    from datasets import concatenate_datasets, load_from_disk
    from transformers import AutoTokenizer
    from chief.train.train import load_model

    torch.manual_seed(a.seed)
    ds = concatenate_datasets([load_from_disk(p).select_columns(
        [c for c in load_from_disk(p).column_names if c in ("input_ids", "assistant_masks")]) for p in a.data])
    lengths = [len(x) for x in ds["input_ids"]]
    keep = [i for i, n in enumerate(lengths) if 2 <= n <= a.max_len]
    ds = ds.select(keep); lengths = [lengths[i] for i in keep]
    has_mask = "assistant_masks" in ds.column_names
    batches = make_batches(lengths, a.tok_batch, a.max_rows, a.seed)
    # optimizer-step boundaries: a step closes when >= rows-step rows have been accumulated
    bounds, acc = [], 0
    for j, (_, b) in enumerate(batches):
        acc += len(b)
        if acc >= a.rows_step or j == len(batches) - 1:
            bounds.append(j); acc = 0
    total = len(bounds) if a.max_steps < 0 else min(a.max_steps, len(bounds))
    print(f"{a.stage}: {len(ds)} rows, {sum(lengths)/1e6:.1f} M tokens, {len(batches)} micro-batches, "
          f"{total} optimizer steps", flush=True)

    tok = AutoTokenizer.from_pretrained(a.model)
    pad = tok.pad_token_id if tok.pad_token_id is not None else tok.eos_token_id
    model = load_model(a.model).cuda()
    model.gradient_checkpointing_enable(); model.config.use_cache = False; model.train()
    params = [p for p in model.parameters() if p.requires_grad]
    opt = KahanAdamW(params, lr=a.lr)
    os.makedirs(a.out, exist_ok=True)
    res = os.path.join(a.out, "_resume")
    step, j0 = 0, 0
    if os.path.exists(os.path.join(res, "state.pt")):
        s = torch.load(os.path.join(res, "state.pt"), map_location="cuda")
        assert s["n_batches"] == len(batches) and s["args"]["lr"] == a.lr, "resume state does not match this run"
        with torch.no_grad():
            for p, w in zip(params, s["params"]):
                p.copy_(w)
        opt.load_state_dict(s["opt"]); step, j0 = s["step"], s["next_batch"]
        del s
        print(f"resumed at optimizer step {step} (micro-batch {j0})", flush=True)

    def save_resume(next_batch):
        os.makedirs(res, exist_ok=True)
        tmp = os.path.join(res, "state.tmp")
        torch.save(dict(step=step, next_batch=next_batch, n_batches=len(batches), args=vars(a),
                        params=[p.data for p in params], opt=opt.state_dict()), tmp)
        os.replace(tmp, os.path.join(res, "state.pt"))

    bset = set(bounds)
    t0, tok_seen, n_tok, loss_sum, log_loss, log_n = time.time(), 0, 0, 0.0, 0.0, 0
    torch.cuda.reset_peak_memory_stats()
    for j in range(j0, len(batches)):
        if step >= total:
            break
        T, bi = batches[j]
        rows = ds[bi]
        ids = torch.full((len(bi), T), pad, dtype=torch.long)
        attn = torch.zeros_like(ids); mask = torch.zeros_like(ids)
        for r, x in enumerate(rows["input_ids"]):
            ids[r, :len(x)] = torch.tensor(x); attn[r, :len(x)] = 1
            mask[r, :len(x)] = torch.tensor(rows["assistant_masks"][r]) if has_mask else 1
        ids, attn, mask = ids.cuda(), attn.cuda(), mask.cuda()
        with torch.autocast("cuda", dtype=torch.bfloat16):
            ls, n = lm_loss_backward(model, ids, attn, mask)
        loss_sum += ls; n_tok += n; tok_seen += int(attn.sum())
        if j in bset:
            scale = 1.0 / max(1, n_tok)                       # token-weighted mean loss over the step
            gn = math.sqrt(sum(float(p.grad.float().pow(2).sum()) for p in params if p.grad is not None)) * scale
            if not math.isfinite(gn):
                print(f"step {step}: non-finite gradient, step skipped", flush=True)
            else:
                opt.step(lr_at(step, total, a.lr), scale * min(1.0, 1.0 / max(gn, 1e-12)))
            for p in params:
                p.grad = None
            log_loss += loss_sum; log_n += n_tok; loss_sum, n_tok = 0.0, 0
            step += 1
            if step % 10 == 0 or step == total or step <= 3:
                el = time.time() - t0
                rate = tok_seen / el
                done = (j + 1 - j0) / max(1, len(batches) - j0)
                print(f"step {step}/{total} loss {log_loss/max(1,log_n):.4f} lr {lr_at(step-1,total,a.lr):.2e} "
                      f"gnorm {gn:.3f} {rate:.0f} tok/s elapsed {el/3600:.2f} h eta {el/done*(1-done)/3600:.1f} h "
                      f"peak {torch.cuda.max_memory_allocated()/2**30:.0f} GiB", flush=True)
                log_loss, log_n = 0.0, 0
            if step % a.save_steps == 0 and step < total:
                save_resume(j + 1)
    model.config.use_cache = True
    model.save_pretrained(a.out, safe_serialization=True)
    tok.save_pretrained(a.out)
    for f in ("chat_template.jinja", "preprocessor_config.json", "video_preprocessor_config.json",
              "processor_config.json", "generation_config.json"):
        src = os.path.join(a.model, f)
        if os.path.exists(src) and not os.path.exists(os.path.join(a.out, f)):
            shutil.copy(src, a.out)
    json.dump(dict(vars(a), steps=step, trainer="train1 (single GPU, KahanAdamW bf16)"),
              open(os.path.join(a.out, "chief_train_args.json"), "w"), indent=1)
    shutil.rmtree(res, ignore_errors=True)
    print(f"TRAIN_DONE {step} steps {(time.time()-t0)/3600:.2f} h -> {a.out}", flush=True)


if __name__ == "__main__":
    main()
