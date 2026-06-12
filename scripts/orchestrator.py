#!/usr/bin/env -S uv run --quiet
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "jinja2>=3.1",
#   "pyyaml>=6.0",
#   "jsonschema>=4.0",
# ]
# ///
"""orchestrator.py — main entry for the ai-friend-factory pipeline.

Workflow per friend:

  1. Load batch.json + apply defaults + archetype merge.
  2. Validate base spec.
  3. Run stages in order. Each stage either:
     - Completes silently → mark done in `.state.json`.
     - Writes `staging/<stage>.task.md` and signals PENDING → orchestrator
       prints `STAGING_PENDING: <id>/<stage>` and exits 0.
  4. After all stages done → render layers → write `system_prompt.md` →
     run evaluator.

Re-running with `--resume` picks up by reading each stage's
`<stage>.out.md`, deep-merging the schema patch, validating against
friend.schema.json, then continuing.

NO LLM calls in this file. All creative work is delegated to the calling
agent via task.md files.
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Make script directory importable so `pipeline.*` and `generators.*` work
# regardless of cwd.
SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import jsonschema  # noqa: E402

from pipeline import (  # noqa: E402
    STAGES,
    STAGE_DONE,
    STAGE_PENDING,
    StageContext,
    deep_update,
)
from render import LayerRenderer  # noqa: E402


SCHEMAS_DIR = SCRIPT_DIR / "schemas"
TEMPLATES_DIR = SKILL_ROOT / "templates" / "layers"
ARCHETYPES_DIR = SKILL_ROOT / "templates" / "friend_archetypes"
MOMENTS_SEEDS = SKILL_ROOT / "templates" / "moments_seeds" / "topic_banks.yaml"
REFERENCES_DIR = SKILL_ROOT / "references"


def load_schemas() -> tuple[dict[str, Any], dict[str, Any]]:
    friend_schema = json.loads((SCHEMAS_DIR / "friend.schema.json").read_text(encoding="utf-8"))
    batch_schema = json.loads((SCHEMAS_DIR / "batch.schema.json").read_text(encoding="utf-8"))
    return friend_schema, batch_schema


def make_validator(friend_schema: dict[str, Any], batch_schema: dict[str, Any]):
    """A jsonschema validator that knows about friend.schema.json $ref."""
    store = {
        friend_schema["$id"]: friend_schema,
        batch_schema["$id"]: batch_schema,
    }
    resolver = jsonschema.RefResolver.from_schema(batch_schema, store=store)
    return jsonschema.Draft202012Validator(batch_schema, resolver=resolver)


def merge_archetype(spec: dict[str, Any], archetype_path: Path) -> dict[str, Any]:
    if not archetype_path.is_file():
        return spec
    arch = json.loads(archetype_path.read_text(encoding="utf-8"))
    for k, v in arch.items():
        if k == "archetype":
            continue
        if k not in spec or spec[k] in (None, "", [], {}):
            spec[k] = v
        elif isinstance(v, dict) and isinstance(spec[k], dict):
            for sk, sv in v.items():
                if sk not in spec[k] or spec[k][sk] in (None, "", [], {}):
                    spec[k][sk] = sv
    return spec


def load_state(friend_dir: Path) -> dict[str, Any]:
    f = friend_dir / ".state.json"
    if not f.is_file():
        return {"stages_done": [], "pending_stage": None, "pending_task": None}
    return json.loads(f.read_text(encoding="utf-8"))


def save_state(friend_dir: Path, state: dict[str, Any]) -> None:
    (friend_dir / ".state.json").write_text(
        json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def init_friend_spec(raw_friend: dict[str, Any], batch: dict[str, Any]) -> dict[str, Any]:
    spec: dict[str, Any] = {}
    defaults = batch.get("defaults") or {}
    deep_update(spec, defaults)
    deep_update(spec, raw_friend)
    spec.setdefault("created_at", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if not spec.get("creator") and batch.get("global_creator"):
        spec["creator"] = batch["global_creator"]
    archetype = spec.get("archetype")
    if archetype:
        merge_archetype(spec, ARCHETYPES_DIR / f"{archetype}.json")
    return spec


def render_and_assemble(
    friend_dir: Path, spec: dict[str, Any], strict: bool
) -> tuple[list[str], str]:
    renderer = LayerRenderer(TEMPLATES_DIR)
    ordered_ids, rendered = renderer.render_all(
        spec, friend_dir, skip_missing_requires=not strict
    )
    sys_prompt = renderer.assemble_system_prompt(rendered, ordered_ids)
    return ordered_ids, sys_prompt


def process_friend(
    raw_friend: dict[str, Any],
    batch: dict[str, Any],
    out_root: Path,
    *,
    rerun_stage: str | None,
    only_friend: str | None,
    friend_schema: dict[str, Any],
) -> tuple[bool, str]:
    """Returns (all_done, status_msg)."""
    fid = raw_friend.get("id")
    if only_friend and only_friend != fid:
        return True, f"skip {fid}"

    spec = init_friend_spec(raw_friend, batch)
    friend_dir = out_root / spec["name"]
    friend_dir.mkdir(parents=True, exist_ok=True)

    # If a previous resume already wrote profile.json, prefer it (it
    # has all the merged patches).
    profile_path = friend_dir / "profile.json"
    if profile_path.is_file():
        try:
            spec = json.loads(profile_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass

    state = load_state(friend_dir)
    state.setdefault("stages_done", [])
    if rerun_stage and rerun_stage in state["stages_done"]:
        # Pop this stage and any later stages so they re-evaluate.
        try:
            idx = next(i for i, s in enumerate(STAGES) if s.name == rerun_stage)
        except StopIteration:
            idx = None
        if idx is not None:
            stage_names_after = {STAGES[i].name for i in range(idx, len(STAGES))}
            state["stages_done"] = [
                s for s in state["stages_done"] if s not in stage_names_after
            ]
        state["pending_stage"] = rerun_stage
        # NOTE: we do NOT delete the agent's out.md — re-running the stage
        # will re-merge it. To force the agent to rewrite, delete it manually.

    ctx = StageContext(
        friend_id=fid,
        friend_dir=friend_dir,
        spec=spec,
        state=state,
        templates_dir=TEMPLATES_DIR,
        archetypes_dir=ARCHETYPES_DIR,
        moments_seeds_path=MOMENTS_SEEDS,
        references_dir=REFERENCES_DIR,
        batch_meta=batch,
    )

    # Run stages in order; skip those already done.
    for stage_cls in STAGES:
        stage = stage_cls()
        if stage.name in state["stages_done"]:
            continue
        try:
            result = stage.run(ctx)
        except Exception as exc:  # noqa: BLE001
            traceback.print_exc()
            return False, f"ERROR in stage {stage.name} for {fid}: {exc}"

        if result.status == STAGE_PENDING:
            state["pending_stage"] = stage.name
            state["pending_task"] = (
                str(result.pending_path.relative_to(friend_dir.parent))
                if result.pending_path else None
            )
            ctx.write_state()
            ctx.write_profile()
            # Render whatever is renderable so the agent can read partial layers.
            try:
                ordered_ids, sys_prompt = render_and_assemble(friend_dir, spec, strict=False)
                if ordered_ids:
                    (friend_dir / "system_prompt.md").write_text(sys_prompt, encoding="utf-8")
            except Exception:
                pass
            print(f"STAGING_PENDING: {fid}/{stage.name}")
            print(f"  task: {result.pending_path}")
            return False, f"pending {stage.name}"

        # DONE
        state["stages_done"].append(stage.name)
        state["pending_stage"] = None
        state["pending_task"] = None
        ctx.write_state()
        ctx.write_profile()

    # All stages done → final schema validation + render.
    try:
        jsonschema.validate(spec, friend_schema)
    except jsonschema.ValidationError as e:
        return False, f"final schema validation failed: {e.message}"

    try:
        ordered_ids, sys_prompt = render_and_assemble(friend_dir, spec, strict=False)
        (friend_dir / "system_prompt.md").write_text(sys_prompt, encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        return False, f"final render failed: {exc}"

    # Run evaluator.
    try:
        from evaluator import evaluate, load_blacklist

        bl = load_blacklist(REFERENCES_DIR / "slop_blacklist.txt")
        report = evaluate(friend_dir, SCHEMAS_DIR / "friend.schema.json", bl)
        (friend_dir / "eval_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        return False, f"evaluator failed: {exc}"

    return True, f"{fid}: complete"


def main() -> int:
    ap = argparse.ArgumentParser(description="ai-friend-factory orchestrator")
    ap.add_argument("--batch", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--resume", action="store_true",
                    help="resume from .state.json + parse staging/<stage>.out.md")
    ap.add_argument("--rerun-stage", type=str, default=None)
    ap.add_argument("--friend", type=str, default=None,
                    help="only process this friend id")
    args = ap.parse_args()

    batch_path: Path = args.batch
    out_root: Path = args.out
    out_root.mkdir(parents=True, exist_ok=True)

    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    friend_schema, batch_schema = load_schemas()

    # Light-weight batch validation (schema $ref to friend.schema is too
    # strict at the friend-level when fields are still being filled, so we
    # only validate top-level structure here).
    if "friends" not in batch or not isinstance(batch["friends"], list):
        print("ERROR: batch.friends must be a list", file=sys.stderr)
        return 2

    any_pending = False
    for raw in batch["friends"]:
        ok, msg = process_friend(
            raw,
            batch,
            out_root,
            rerun_stage=args.rerun_stage,
            only_friend=args.friend,
            friend_schema=friend_schema,
        )
        print(f"[{raw.get('id')}] {msg}")
        if not ok:
            any_pending = True

    if any_pending:
        print("\nOne or more friends still pending. Fill the indicated "
              "staging/*.out.md and re-run with --resume.")
        return 0  # exit 0 so the agent can read STAGING_PENDING and act
    print("\nALL_DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
