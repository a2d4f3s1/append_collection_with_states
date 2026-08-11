"""Peek helpers for reading metadata from external .blend files.

External .blend access strategy:
- Pure name listing (scenes/collections) uses libraries.load() without populating data_to,
  so no datablocks are created and no library reference remains.
- View layer enumeration and state snapshot require link=True with the target Scene,
  because LayerCollection state lives on Scene.view_layers. The finally block removes
  only what that link pass brought in, so a Library or Scene the host file already
  linked from the same path survives untouched.
"""
from __future__ import annotations

import os
from contextlib import contextmanager
from typing import Dict, List, Optional, Set, Tuple

import bpy


STATE_KEYS = ("exclude", "hide_viewport", "holdout", "indirect_only")


def _normalize(filepath: str) -> str:
    return os.path.normcase(os.path.abspath(bpy.path.abspath(filepath)))


def _scene_key(scene: bpy.types.Scene) -> Tuple[str, str]:
    """Identity of a Scene datablock across the link pass (name + owning library)."""
    lib = scene.library
    return (scene.name, _normalize(lib.filepath) if lib is not None else "")


def peek_scene_and_collection_names(filepath: str) -> Tuple[List[str], List[str]]:
    """Read scene and top-level datablock names from a .blend without loading them."""
    with bpy.data.libraries.load(filepath, link=False) as (data_from, data_to):
        scene_names = list(data_from.scenes)
        collection_names = list(data_from.collections)
    return scene_names, collection_names


@contextmanager
def _temporary_linked_scene(filepath: str, scene_name: str):
    """Link a Scene from an external .blend for read-only inspection, then drop it.

    Cleanup is limited to datablocks this call created. If the host file already links
    the same .blend (or even the same Scene), those pre-existing datablocks are reused
    for the inspection and left in place afterwards -- removing them would silently
    destroy the user's own links.
    """
    target = _normalize(filepath)

    known_libs = {lib.name for lib in bpy.data.libraries}
    known_scenes = {_scene_key(scene) for scene in bpy.data.scenes}

    found = False
    with bpy.data.libraries.load(filepath, link=True) as (data_from, data_to):
        if scene_name in data_from.scenes:
            data_to.scenes = [scene_name]
            found = True

    linked_scene = None
    if found:
        for scene in bpy.data.scenes:
            if scene.library is None:
                continue
            if _normalize(scene.library.filepath) != target:
                continue
            if scene.name == scene_name:
                linked_scene = scene
                break

    scene_is_ours = (
        linked_scene is not None and _scene_key(linked_scene) not in known_scenes
    )

    try:
        yield linked_scene
    finally:
        if scene_is_ours and linked_scene is not None:
            try:
                bpy.data.scenes.remove(linked_scene)
            except (ReferenceError, RuntimeError):
                pass
        for lib in list(bpy.data.libraries):
            try:
                if lib.name in known_libs:
                    continue
                if _normalize(lib.filepath) == target:
                    bpy.data.libraries.remove(lib)
            except (ReferenceError, RuntimeError):
                pass


def peek_scene_collections_and_vls(
    filepath: str, scene_name: str
) -> Tuple[Set[str], List[str]]:
    """Return (collections in the scene's tree, view layer names) in one link pass."""
    colls: Set[str] = set()
    vls: List[str] = []

    with _temporary_linked_scene(filepath, scene_name) as scene:
        if scene is None:
            return colls, vls
        vls = [vl.name for vl in scene.view_layers]

        def walk(coll: bpy.types.Collection) -> None:
            colls.add(coll.name)
            for child in coll.children:
                walk(child)

        for child in scene.collection.children:
            walk(child)

    return colls, vls


def snapshot_layer_states(
    filepath: str, scene_name: str, vl_name: str
) -> Dict[str, Dict[str, bool]]:
    """Map collection name -> {state_key: bool} for the given Scene/VL."""
    states: Dict[str, Dict[str, bool]] = {}

    with _temporary_linked_scene(filepath, scene_name) as scene:
        if scene is None:
            return states
        vl: Optional[bpy.types.ViewLayer] = scene.view_layers.get(vl_name)
        if vl is None:
            return states

        def walk(lc: bpy.types.LayerCollection) -> None:
            states[lc.collection.name] = {
                "exclude": lc.exclude,
                "hide_viewport": lc.hide_viewport,
                "holdout": lc.holdout,
                "indirect_only": lc.indirect_only,
            }
            for child in lc.children:
                walk(child)

        for child in vl.layer_collection.children:
            walk(child)

    return states
