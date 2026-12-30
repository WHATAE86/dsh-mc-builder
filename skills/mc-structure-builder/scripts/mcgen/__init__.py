"""mcgen — tiny toolkit for generating Minecraft Litematica (.litematic) structures.

Public API:
    from mcgen import Grid, write_litematic, read_litematic, validate_litematic
    from mcgen import audit, render, shapes
"""
from .grid import Grid, canonical_state
from .litematic import write_litematic, read_litematic, validate_litematic
from . import audit, render, shapes

__all__ = [
    "Grid", "canonical_state", "write_litematic", "read_litematic",
    "validate_litematic", "audit", "render", "shapes",
]
__version__ = "0.3.0"
