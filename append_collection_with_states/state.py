"""WindowManager-attached state, EnumProperty items callbacks, and peek cache.

State lives on `bpy.types.WindowManager.acws` so it is transient (not saved with .blend).
The `_peek_cache` module-level dict caches data read from external .blend files;
EnumProperty items callbacks fire frequently, so re-linking on every call would be
unacceptable performance-wise.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

import bpy
from bpy.props import (
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import PropertyGroup

from . import peek


_FALLBACK_ENUM: List[Tuple[str, str, str]] = [("__none__", "<none>", "")]

# Per-filepath cache. See module docstring.
_peek_cache: Dict[str, Dict] = {}


def get_cache(filepath: str) -> Dict:
    return _peek_cache.setdefault(peek._normalize(filepath), {})


def clear_cache(filepath: str = "") -> None:
    if filepath:
        _peek_cache.pop(peek._normalize(filepath), None)
    else:
        _peek_cache.clear()


def _ensure_scene_data(filepath: str, scene_name: str) -> None:
    cache = get_cache(filepath)
    scene_colls = cache.setdefault("scene_colls", {})
    scene_vls = cache.setdefault("scene_vls", {})
    if scene_name in scene_colls and scene_name in scene_vls:
        return
    try:
        colls, vls = peek.peek_scene_collections_and_vls(filepath, scene_name)
    except Exception:
        colls, vls = set(), []
    scene_colls[scene_name] = colls
    scene_vls[scene_name] = vls


def _vl_choice_items(self, context):
    fp = self.filepath
    if not fp:
        return _FALLBACK_ENUM
    if self.collection_index < 0 or self.collection_index >= len(self.collection_items):
        return _FALLBACK_ENUM
    selected_coll = self.collection_items[self.collection_index].name

    cache = get_cache(fp)
    items: List[Tuple[str, str, str]] = []
    for scene_name in cache.get("scenes", []):
        _ensure_scene_data(fp, scene_name)
        if selected_coll not in cache.get("scene_colls", {}).get(scene_name, set()):
            continue
        for vl in cache.get("scene_vls", {}).get(scene_name, []):
            items.append((f"{scene_name}::{vl}", f"{scene_name} > {vl}", ""))

    return items if items else list(_FALLBACK_ENUM)


class ACWS_PG_collection_item(PropertyGroup):
    name: StringProperty()


class ACWS_PG_state(PropertyGroup):
    filepath: StringProperty(name="File", subtype='FILE_PATH')

    collection_items: CollectionProperty(type=ACWS_PG_collection_item)
    collection_index: IntProperty(default=-1)

    view_layer_choice: EnumProperty(name="View Layer", items=_vl_choice_items)

    pull_exclude: BoolProperty(name="Exclude", default=True)
    pull_hide_viewport: BoolProperty(name="Hide Viewport", default=True)
    pull_holdout: BoolProperty(name="Holdout", default=True)
    pull_indirect_only: BoolProperty(name="Indirect Only", default=True)

    opt_active_collection: BoolProperty(name="Active Collection", default=True)
    opt_instance_collections: BoolProperty(name="Instance Collections", default=False)
    opt_reuse_local: BoolProperty(name="Reuse Local Data", default=False)
    opt_set_fake: BoolProperty(name="Set Fake User", default=False)

    show_pull_states: BoolProperty(default=True)
    show_append_options: BoolProperty(default=False)

    auto_consolidate_cryptoasset: BoolProperty(
        name="Auto-parent CryptoAsset.NNN",
        description="After append, re-parent CryptoAsset.NNN under the youngest CryptoAsset in the scene",
        default=True,
    )


classes = (
    ACWS_PG_collection_item,
    ACWS_PG_state,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.acws = PointerProperty(type=ACWS_PG_state)


def unregister():
    if hasattr(bpy.types.WindowManager, "acws"):
        del bpy.types.WindowManager.acws
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
    _peek_cache.clear()
