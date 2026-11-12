"""Expose historical module names from the versioned prototype directories."""

from pathlib import Path


_directory = Path(__file__).parent
__path__.extend([
    str(_directory / "npc_runtime_411_to_v6_4" / "prototype"),
    str(_directory / "npc_personality_g1" / "prototype"),
])
