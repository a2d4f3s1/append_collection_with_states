"""Append Collection with States — Blender Extension entry point.

Extension manifest: blender_manifest.toml
"""
from . import operators, prefs, state, ui


def register():
    prefs.register()
    state.register()
    operators.register()
    ui.register()


def unregister():
    ui.unregister()
    operators.unregister()
    state.unregister()
    prefs.unregister()
