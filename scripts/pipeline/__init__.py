"""Pipeline stages.

Each stage exports `run(ctx) -> StageResult`.
"""
from .base import (
    Stage,
    StageContext,
    StageResult,
    STAGE_DONE,
    STAGE_PENDING,
    STAGE_ORDER,
    deep_update,
    parse_out_md,
    write_task_md,
)
from .stage_identity import IdentityStage
from .stage_persona import PersonaStage
from .stage_relationship import RelationshipStage
from .stage_dynamics import DynamicsTextStage
from .stage_capability import CapabilityStage
from .stage_knowledge import KnowledgeStage
from .stage_tools import ToolsStage
from .stage_eval import EvalStage

STAGES: list[type[Stage]] = [
    IdentityStage,
    PersonaStage,
    RelationshipStage,
    DynamicsTextStage,
    CapabilityStage,
    KnowledgeStage,
    ToolsStage,
    EvalStage,
]

__all__ = [
    "Stage",
    "StageContext",
    "StageResult",
    "STAGE_DONE",
    "STAGE_PENDING",
    "STAGE_ORDER",
    "STAGES",
    "deep_update",
    "parse_out_md",
    "write_task_md",
    "IdentityStage",
    "PersonaStage",
    "RelationshipStage",
    "DynamicsTextStage",
    "CapabilityStage",
    "KnowledgeStage",
    "ToolsStage",
    "EvalStage",
]
