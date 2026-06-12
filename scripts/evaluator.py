#!/usr/bin/env -S uv run --quiet
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0", "jsonschema>=4.0"]
# ///
"""evaluator.py — deterministic metrics + merge of agent's subjective scores.

Produces `out/<id>/eval_report.json`. NO LLM calls.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

import jsonschema


URL_RE = re.compile(r"https?://[^\s)\]]+", re.IGNORECASE)


def shannon_entropy(counts: list[int]) -> float:
    total = sum(counts)
    if total == 0:
        return 0.0
    h = 0.0
    for c in counts:
        if c <= 0:
            continue
        p = c / total
        h -= p * math.log2(p)
    return round(h, 4)


def scan_slop(text: str, blacklist: list[str]) -> list[str]:
    hits: list[str] = []
    low = text
    for needle in blacklist:
        n = needle.strip()
        if not n or n.startswith("#"):
            continue
        if n in low:
            hits.append(n)
    return hits


def load_blacklist(path: Path) -> list[str]:
    if not path.is_file():
        return []
    return [
        line.strip()
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]


def evaluate(friend_dir: Path, schema_path: Path, blacklist: list[str]) -> dict[str, Any]:
    profile_path = friend_dir / "profile.json"
    sys_prompt_path = friend_dir / "system_prompt.md"
    if not profile_path.exists():
        raise FileNotFoundError(f"profile.json missing: {profile_path}")
    spec = json.loads(profile_path.read_text(encoding="utf-8"))

    # Schema validation.
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    schema_valid = True
    schema_errors: list[str] = []
    try:
        jsonschema.validate(spec, schema)
    except jsonschema.ValidationError as e:
        schema_valid = False
        schema_errors.append(e.message)

    # Shannon entropy on recent_posts modality.
    posts = ((spec.get("dynamics") or {}).get("recent_posts") or [])
    modality_counter = Counter(p.get("kind") for p in posts if isinstance(p, dict))
    modality_h = shannon_entropy(list(modality_counter.values()))

    # Topic seeds entropy (as a sanity check).
    seeds = (spec.get("dynamics") or {}).get("topic_seeds") or []
    seed_counter = Counter(seeds)
    seed_h = shannon_entropy(list(seed_counter.values()))

    # KB citation count.
    kb_citations: dict[str, int] = {}
    kb_dir = friend_dir / "kb"
    if kb_dir.is_dir():
        for f in kb_dir.glob("*.md"):
            if f.name.endswith(".raw.md"):
                continue
            text = f.read_text(encoding="utf-8")
            kb_citations[f.name] = len(URL_RE.findall(text))

    # Slop hits — scan ONLY user-facing surfaces (recent_posts text + kb digests).
    # We deliberately do NOT scan system_prompt.md because L0 quotes some slop
    # strings as anti-pattern examples (e.g. "作为 AI 助手" appears as a DON'T).
    corpus_parts: list[str] = []
    for p in posts:
        if isinstance(p, dict) and isinstance(p.get("text"), str):
            corpus_parts.append(p["text"])
        if isinstance(p, dict) and isinstance(p.get("comment"), str):
            corpus_parts.append(p["comment"])
    if kb_dir.is_dir():
        for f in kb_dir.glob("*.md"):
            if f.name.endswith(".raw.md"):
                continue
            corpus_parts.append(f.read_text(encoding="utf-8"))
    corpus = "\n".join(corpus_parts)
    slop_hits = scan_slop(corpus, blacklist) if corpus else []

    # Subjective scores (from agent).
    subjective = {}
    needs_revision = False
    rerun_stages: list[str] = []
    scores_path = friend_dir / "eval" / "scores.json"
    if scores_path.is_file():
        try:
            subjective = json.loads(scores_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            subjective = {"_error": f"scores.json parse: {e}"}
        for key, stage in (
            ("persona_consistency", "persona"),
            ("refusal_coverage", "persona"),
            ("moments_diversity", "dynamics-text"),
            ("retrieval_grounding", "knowledge"),
        ):
            v = subjective.get(key)
            if isinstance(v, (int, float)) and v < 6:
                needs_revision = True
                if stage not in rerun_stages:
                    rerun_stages.append(stage)
    else:
        subjective = {"_note": "eval/scores.json not present"}

    if not schema_valid or slop_hits:
        # Schema/slop issues are deterministic blockers.
        needs_revision = True

    report = {
        "friend_id": spec.get("id"),
        "deterministic": {
            "shannon_modality": modality_h,
            "shannon_topic_seeds": seed_h,
            "kb_citations": kb_citations,
            "slop_hits": slop_hits,
            "schema_valid": schema_valid,
            "schema_errors": schema_errors,
            "post_count": len(posts),
        },
        "subjective": subjective,
        "needs_revision": needs_revision,
        "rerun_stages": rerun_stages,
    }
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("friend_dir", type=Path)
    ap.add_argument("--schema", type=Path,
                    default=Path(__file__).parent / "schemas" / "friend.schema.json")
    ap.add_argument("--blacklist", type=Path,
                    default=Path(__file__).parent.parent / "references" / "slop_blacklist.txt")
    ap.add_argument("--out", type=Path, default=None)
    args = ap.parse_args()

    bl = load_blacklist(args.blacklist)
    report = evaluate(args.friend_dir, args.schema, bl)
    out_path = args.out or (args.friend_dir / "eval_report.json")
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
