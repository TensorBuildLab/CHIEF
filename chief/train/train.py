"""Full-parameter training (CPT or SFT) on pre-tokenised data from chief.train.prep, FSDP over the local GPUs.

    torchrun --nproc_per_node 3 -m chief.train.train --stage sft \
        --model /srv/data1/liangzhang/models/Qwen3.5-4B --data data/chief/train/tok/qwen35/sft \
        --out ckpt/qwen35-4b-sft --lr 1e-5 --epochs 1

CPT rows have only `input_ids` (all tokens trained); SFT rows carry `assistant_masks`. The multimodal checkpoint is
trained as a whole (vision tower frozen, text-only inputs) and saved in the original format so vLLM can serve it.
"""
from __future__ import annotations

import argparse
import json
import os

import torch


def load_model(path):
    from transformers import AutoConfig, AutoModelForCausalLM, AutoModelForImageTextToText
    cfg = AutoConfig.from_pretrained(path)
    cls = AutoModelForImageTextToText if hasattr(cfg, "vision_config") else AutoModelForCausalLM
    m = cls.from_pretrained(path, dtype=torch.bfloat16, attn_implementation="sdpa")
    for n, p in m.named_parameters():
        if any(k in n for k in ("visual", "vision_tower", "audio_tower", "embed_vision", "embed_audio")):
            p.requires_grad_(False)
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["cpt", "sft"], required=True)
    ap.add_argument("--model", required=True); ap.add_argument("--data", required=True, nargs="+")
    ap.add_argument("--out", required=True); ap.add_argument("--lr", type=float, default=1e-5)
    ap.add_argument("--epochs", type=float, default=1.0); ap.add_argument("--max-len", type=int, default=16384)
    ap.add_argument("--bs", type=int, default=4); ap.add_argument("--ga", type=int, default=8)
    ap.add_argument("--max-steps", type=int, default=-1); ap.add_argument("--save-steps", type=int, default=1000)
    ap.add_argument("--layer-cls", default=None, help="decoder layer class for FSDP wrapping (auto-detected)")
    a = ap.parse_args()
    from datasets import concatenate_datasets, load_from_disk
    from transformers import AutoTokenizer
    from trl import SFTConfig, SFTTrainer

    ds = concatenate_datasets([load_from_disk(p) for p in a.data])
    keep = [c for c in ds.column_names if c in ("input_ids", "assistant_masks")]
    ds = ds.select_columns(keep).filter(lambda x: len(x["input_ids"]) <= a.max_len, num_proc=8).shuffle(seed=0)
    tok = AutoTokenizer.from_pretrained(a.model)
    model = load_model(a.model)
    layer_cls = a.layer_cls or next(type(m).__name__ for m in model.modules() if type(m).__name__.endswith("DecoderLayer"))
    cfg = SFTConfig(
        output_dir=a.out, learning_rate=a.lr, num_train_epochs=a.epochs, max_steps=a.max_steps,
        per_device_train_batch_size=a.bs, gradient_accumulation_steps=a.ga, lr_scheduler_type="cosine",
        warmup_steps=0.03, weight_decay=0.0, bf16=True, logging_steps=10, save_steps=a.save_steps,
        save_total_limit=2, report_to=[], gradient_checkpointing=True, max_length=a.max_len,
        dataset_kwargs={"skip_prepare_dataset": False}, completion_only_loss=False,
        assistant_only_loss=False, packing=False, train_sampling_strategy="group_by_length", dataloader_num_workers=2,
        fsdp="full_shard auto_wrap", fsdp_config={"transformer_layer_cls_to_wrap": [layer_cls], "version": 2,
                                                  "state_dict_type": "FULL_STATE_DICT", "cpu_ram_efficient_loading": True,
                                                  "activation_checkpointing": False},
        save_only_model=True, seed=0, adam_beta2=0.95, max_grad_norm=1.0,
    )
    tr = SFTTrainer(model=model, args=cfg, train_dataset=ds, processing_class=tok)
    tr.train()
    tr.save_model(a.out)
    if tr.accelerator.is_main_process:
        tok.save_pretrained(a.out)
        for f in ("chat_template.jinja", "preprocessor_config.json", "video_preprocessor_config.json",
                  "processor_config.json", "generation_config.json"):
            src = os.path.join(a.model, f)
            if os.path.exists(src) and not os.path.exists(os.path.join(a.out, f)):
                import shutil
                shutil.copy(src, a.out)
        json.dump(vars(a), open(os.path.join(a.out, "chief_train_args.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
