"""Generators wrap external CLIs / file-validation as deterministic tools.

None of these call any LLM directly. Each generator either invokes a
subprocess (nano-banana-pro, opencli, npx skills) or simply validates /
relays JSON written by the calling agent (gen_video).
"""
from .base import Generator, ContentArtifact, GeneratorError, run_subprocess
from .gen_image import ImageGenerator
from .gen_video import VideoGenerator
from .gen_share import ShareGenerator
from .gen_skills import SkillsGenerator
from .gen_search import SearchGenerator

__all__ = [
    "Generator",
    "ContentArtifact",
    "GeneratorError",
    "run_subprocess",
    "ImageGenerator",
    "VideoGenerator",
    "ShareGenerator",
    "SkillsGenerator",
    "SearchGenerator",
]
