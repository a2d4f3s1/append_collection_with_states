"""WindowManager-attached state, EnumProperty items callbacks, and peek cache.

State lives on `bpy.types.WindowManager.acws` so it is transient (not saved with .blend).
The `_peek_cache` module-level dict caches data read from external .blend files;
EnumProperty items callbacks fire frequently, so re-linking on every call would be
unacceptable performance-wise. `_enum_items_ref` keeps the item tuples handed to
Blender alive, which the EnumProperty callback contract requires.

Every collection row owns the View Layer its states come from, plus a checkbox. A dynamic
enum stores its value as an int index, so replacing the candidate list makes the old index
resolve to a *different* identifier instead of failing (measured: 'A2' -> 'B2'). Comparing
identifiers cannot catch that, so row values and the bulk value are re-initialised
explicitly whenever the source file changes, and reads go through `effective_vl()`.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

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

# Shown for a collection that is in no scene tree, so no View Layer state exists for it.
# An items callback must never return an empty list: assignment then raises TypeError.
_NO_VL_ENUM: List[Tuple[str, str, str]] = [("__none__", "(no view layer)", "")]

# Per-filepath cache. See module docstring.
_peek_cache: Dict[str, Dict] = {}

# Snapshot cache keyed by (normalized filepath, scene name, view layer name). Without it a
# multi-collection append would re-link the source once per row.
_layer_state_cache: Dict[Tuple[str, str, str], Dict[str, Dict[str, bool]]] = {}

# Blender does not own the strings an EnumProperty items callback returns; the API docs
# warn that the enum "will misbehave or even crash" unless Python keeps a reference to
# them. Newly built item tuples are therefore parked here, keyed by
# (normalized filepath, collection name), for as long as that selection can be shown.
# The bulk ("Change All") enum uses an empty collection name as its slot.
_enum_items_ref: Dict[Tuple[str, str], List[Tuple[str, str, str]]] = {}

_BULK_REF_SLOT = ""


def get_cache(filepath: str) -> Dict:
    return _peek_cache.setdefault(peek._normalize(filepath), {})


def clear_cache(filepath: str = "") -> None:
    if filepath:
        key = peek._normalize(filepath)
        _peek_cache.pop(key, None)
        for ref_key in [k for k in _enum_items_ref if k[0] == key]:
            del _enum_items_ref[ref_key]
        for state_key in [k for k in _layer_state_cache if k[0] == key]:
            del _layer_state_cache[state_key]
    else:
        _peek_cache.clear()
        _enum_items_ref.clear()
        _layer_state_cache.clear()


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


def encode_vl(scene_name: str, vl_name: str) -> str:
    return f"{scene_name}::{vl_name}"


def decode_vl(encoded: str) -> Optional[Tuple[str, str]]:
    if "::" not in encoded:
        return None
    scene_name, vl_name = encoded.split("::", 1)
    return scene_name, vl_name


def label_for(encoded: str) -> str:
    decoded = decode_vl(encoded)
    if decoded is None:
        return encoded
    return f"{decoded[0]} > {decoded[1]}"


def _park_items(
    ref_key: Tuple[str, str], values: List[str]
) -> List[Tuple[str, str, str]]:
    """Return parked item tuples for `values`, rebuilding only when the set changed."""
    cached = _enum_items_ref.get(ref_key)
    if cached is not None and [item[0] for item in cached] == values:
        return cached
    items = [(value, label_for(value), "") for value in values]
    _enum_items_ref[ref_key] = items
    return items


def all_vl_values(filepath: str) -> List[str]:
    """Every `scene::view_layer` in the source file, in scene order."""
    if not filepath:
        return []
    cache = get_cache(filepath)
    values: List[str] = []
    for scene_name in cache.get("scenes", []):
        _ensure_scene_data(filepath, scene_name)
        for vl_name in cache.get("scene_vls", {}).get(scene_name, []):
            values.append(encode_vl(scene_name, vl_name))
    return values


def vl_candidates(filepath: str, coll_name: str) -> List[str]:
    """`scene::view_layer` values whose scene tree contains `coll_name`."""
    if not filepath or not coll_name:
        return []
    cache = get_cache(filepath)
    values: List[str] = []
    for scene_name in cache.get("scenes", []):
        _ensure_scene_data(filepath, scene_name)
        if coll_name not in cache.get("scene_colls", {}).get(scene_name, set()):
            continue
        for vl_name in cache.get("scene_vls", {}).get(scene_name, []):
            values.append(encode_vl(scene_name, vl_name))
    return values


def _state_of(context) -> Optional["ACWS_PG_state"]:
    """The add-on state; items callbacks may receive context=None."""
    wm = getattr(context, "window_manager", None) if context is not None else None
    if wm is None:
        wm = getattr(bpy.context, "window_manager", None)
    return getattr(wm, "acws", None) if wm is not None else None


def _vl_choice_items(self, context):
    """Items for the bulk ("Change All View Layer") enum: every VL in the file."""
    values = all_vl_values(self.filepath)
    if not values:
        return _FALLBACK_ENUM
    return _park_items((peek._normalize(self.filepath), _BULK_REF_SLOT), values)


def _row_vl_items(self, context):
    """Items for one collection row: only the VLs whose scene contains it."""
    st = _state_of(context)
    filepath = st.filepath if st is not None else ""
    values = vl_candidates(filepath, self.name)
    if not values:
        return _NO_VL_ENUM
    return _park_items((peek._normalize(filepath), self.name), values)


def _on_row_selected(self, context):
    """Give a freshly checked row a concrete View Layer to pull from."""
    if not self.selected:
        return
    st = _state_of(context)
    if st is not None:
        init_row_vl(st, self)


def init_row_vl(st: "ACWS_PG_state", item: "ACWS_PG_collection_item") -> None:
    """Seed a row from the bulk value when possible, else from its first candidate."""
    candidates = vl_candidates(st.filepath, item.name)
    if not candidates:
        return
    bulk = st.view_layer_choice
    target = bulk if bulk in candidates else candidates[0]
    try:
        item.vl_choice = target
    except TypeError:
        pass


def reset_bulk_choice(st: "ACWS_PG_state") -> None:
    """Re-seed the bulk value. Required on file switch: see module docstring."""
    values = all_vl_values(st.filepath)
    try:
        st.view_layer_choice = values[0] if values else "__none__"
    except TypeError:
        pass


def reset_rows(st: "ACWS_PG_state") -> None:
    """Back to the state right after Browse: nothing checked, first candidate each."""
    for item in st.collection_items:
        item.selected = False
        candidates = vl_candidates(st.filepath, item.name)
        if not candidates:
            continue
        try:
            item.vl_choice = candidates[0]
        except TypeError:
            pass


def selected_rows(st: "ACWS_PG_state") -> List["ACWS_PG_collection_item"]:
    return [item for item in st.collection_items if item.selected]


def effective_vl(st: "ACWS_PG_state", item: "ACWS_PG_collection_item") -> str:
    """The value actually used, or "" when the collection has no View Layer at all."""
    candidates = vl_candidates(st.filepath, item.name)
    if not candidates:
        return ""
    value = item.vl_choice
    return value if value in candidates else candidates[0]


def get_layer_states(
    filepath: str, scene_name: str, vl_name: str
) -> Dict[str, Dict[str, bool]]:
    """Cached `peek.snapshot_layer_states()`; several rows often share one View Layer."""
    key = (peek._normalize(filepath), scene_name, vl_name)
    states = _layer_state_cache.get(key)
    if states is None:
        states = peek.snapshot_layer_states(filepath, scene_name, vl_name)
        _layer_state_cache[key] = states
    return states


class ACWS_PG_collection_item(PropertyGroup):
    name: StringProperty()
    selected: BoolProperty(
        name="Include",
        description="Append this collection",
        default=False,
        update=_on_row_selected,
    )
    vl_choice: EnumProperty(
        name="View Layer",
        description="View Layer this collection pulls its states from",
        items=_row_vl_items,
    )


class ACWS_PG_state(PropertyGroup):
    filepath: StringProperty(name="File", subtype='FILE_PATH')

    collection_items: CollectionProperty(type=ACWS_PG_collection_item)
    collection_index: IntProperty(default=-1)

    view_layer_choice: EnumProperty(
        name="View Layer",
        description="View Layer applied to checked rows by Apply, and to newly checked rows",
        items=_vl_choice_items,
    )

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
    _enum_items_ref.clear()
    _layer_state_cache.clear()
