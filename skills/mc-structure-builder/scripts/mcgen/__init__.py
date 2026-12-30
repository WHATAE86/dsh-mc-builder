"""mcgen — tiny toolkit for generating Minecraft Litematica (.litematic) structures.

Public API:
    from mcgen import Grid, write_litematic, read_litematic, validate_litematic
    from mcgen import audit, render
"""
from .grid import Grid, canonical_state
from .litematic import write_litematic, read_litematic, validate_litematic
from . import audit, render

__all__ = [
    "Grid", "canonical_state", "write_litematic", "read_litematic",
    "validate_litematic", "audit", "render",
]
__version__ = "0.1.0"
