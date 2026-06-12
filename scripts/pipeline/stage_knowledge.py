"""Stage 6 — knowledge: deep_research per declared knowledge_domain.

For each `capability.knowledge_domains[*]`, the script invokes
`gen_search` to produce `kb/<domain>.raw.md`, then writes a per-domain
`knowledge-<domain>.task.md` asking the agent to digest that raw file
into `kb/<domain>.md` with cited URLs. The agent's `out.md` references
the on-disk path it wrote.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .base import Stage, StageContext, StageResult, STAGE_DONE, STAGE_PENDING, write_task_md, parse_out_md


def _slug(s: str) -> str:
    s = re.sub(r"\s+", "_", s.strip())
    return re.sub(r"[^A-Za-z0-9_一-鿿-]", "", s)[:32] or "domain"


class KnowledgeStage(Stage):
    name = "knowledge"

    def run(self, ctx: StageContext) -> StageResult:
        spec = ctx.spec
        cap = spec.get("capability") or {}
        domains = cap.get("knowledge_domains") or []
        if not domains:
            return StageResult(status=STAGE_DONE)

        kb_dir = ctx.friend_dir / "kb"
        kb_dir.mkdir(parents=True, exist_ok=True)

        from generators.gen_search import SearchGenerator

        kb_files: list[str] = list(cap.get("kb_files") or [])
        pending_paths: list[Path] = []

        for domain in domains:
            if not isinstance(domain, dict):
                continue
            name = domain.get("name") or "domain"
            slug = _slug(name)
            seed = domain.get("seed_query") or name
            raw_path = kb_dir / f"{slug}.raw.md"
            digest_path = kb_dir / f"{slug}.md"

            # 1. Deterministic raw fetch.
            if not raw_path.exists():
                try:
                    SearchGenerator().build(
                        spec, self.task_md_path(ctx),
                        query=str(seed), out_path=raw_path,
                    )
                except Exception as exc:  # noqa: BLE001
                    print(f"WARN: gen_search failed for '{name}': {exc}")
                    raw_path.write_text(
                        f"# Raw research dump for `{seed}`\n\n[FETCH FAILED] {exc}\n",
                        encoding="utf-8",
                    )

            # 2. Agent digest.
            task_path = ctx.staging_dir / f"knowledge-{slug}.task.md"
            out_path = ctx.staging_dir / f"knowledge-{slug}.out.md"

            if digest_path.exists() and out_path.exists():
                # Already merged in a previous resume — skip.
                if str(digest_path.relative_to(ctx.friend_dir)) not in kb_files:
                    kb_files.append(str(digest_path.relative_to(ctx.friend_dir)))
                continue

            if out_path.exists():
                # Merge digest from out.md body into kb/<domain>.md.
                try:
                    fm, body = parse_out_md(out_path)
                except ValueError as e:
                    write_task_md(
                        task_path,
                        frontmatter=_kn_task_fm(ctx, name, slug, seed, raw_path, digest_path),
                        body=_kn_task_body(name, raw_path),
                        extra_errors=str(e),
                    )
                    pending_paths.append(task_path)
                    continue
                # Body becomes the digest file.
                digest_path.write_text(body.strip() + "\n", encoding="utf-8")
                rel = str(digest_path.relative_to(ctx.friend_dir))
                if rel not in kb_files:
                    kb_files.append(rel)
            else:
                write_task_md(
                    task_path,
                    frontmatter=_kn_task_fm(ctx, name, slug, seed, raw_path, digest_path),
                    body=_kn_task_body(name, raw_path),
                )
                pending_paths.append(task_path)

        if kb_files:
            cap["kb_files"] = kb_files
            spec["capability"] = cap

        if pending_paths:
            return StageResult(
                status=STAGE_PENDING,
                pending_path=pending_paths[0],
                message=f"{len(pending_paths)} knowledge domain(s) awaiting digest",
            )
        return StageResult(status=STAGE_DONE)


def _kn_task_fm(
    ctx: StageContext, name: str, slug: str, seed: str, raw_path: Path, digest_path: Path
) -> dict[str, Any]:
    return {
        "friend_id": ctx.friend_id,
        "stage": f"knowledge-{slug}",
        "domain_name": name,
        "seed_query": seed,
        "raw_input": str(raw_path.relative_to(ctx.friend_dir)),
        "digest_output": str(digest_path.relative_to(ctx.friend_dir)),
    }


def _kn_task_body(name: str, raw_path: Path) -> str:
    return f"""# Stage: knowledge — digest `{name}`

## 原始材料
读 `{raw_path}` 里抓回来的若干篇内容（如果是 [MOCK]，凭你已有知识写）。

## 你要做的

写一份 `kb/<domain>.md` digest：
- 5–10 条**带来源 URL** 的事实/观点 claim
- 每条 1–2 句中文，**禁止** AI slop（"综上所述", "首先..."）
- 引用格式：`(source: <url>)` 或 markdown link

## 输出格式

```markdown
---
schema_patch: {{}}
digest_for: {name}
---

# {name} — Knowledge digest

- claim 1。 (source: https://...)
- claim 2。 ([来源](https://...))
- ...
```

orchestrator 会把 body 部分原样写到 `kb/<domain>.md`，并把路径补进
`capability.kb_files`。
"""
