"""Pipeline de iluminacao 2D com shadow map 1D na GPU e profiler por estagio."""

from src.rendering.lighting.occluder_map import OccluderMapTexture, rasterize_occluders
from src.rendering.lighting.pipeline import LightingPipeline, LightingRenderStats
from src.rendering.lighting.profiler import STAGE_NAMES, GpuProfiler

__all__ = [
    "GpuProfiler",
    "LightingPipeline",
    "LightingRenderStats",
    "OccluderMapTexture",
    "STAGE_NAMES",
    "rasterize_occluders",
]
