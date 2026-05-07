"""Apply LayerCollection states to the active View Layer after appending."""
from __future__ import annotations

from typing import Dict, Iterable, Mapping, Optional, Sequence

import bpy

from .peek import STATE_KEYS


def find_layer_collection(
    root: bpy.types.LayerCollection, coll_name: str
) -> Optional[bpy.types.LayerCollection]:
    if root.collection.name == coll_name:
        return root
    for child in root.children:
        found = find_layer_collection(child, coll_name)
        if found is not None:
            return found
    return None


def build_name_map(
    source_names: Iterable[str],
    before: Iterable[str],
    after: Iterable[str],
) -> Dict[str, str]:
    """Map source collection name -> local name (post-append).

    `before` / `after` are bpy.data.collections name sets surrounding wm.append().
    For each source name, prefer an exact match in `after - before`; otherwise the
    most likely renamed candidate (source_name + ".001" / ".002" ...).
    """
    new_local = set(after) - set(before)
    mapping: Dict[str, str] = {}

    for src in source_names:
        if src in new_local:
            mapping[src] = src
            new_local.discard(src)
            continue
        # Pick a numeric suffix candidate that wasn't taken yet.
        candidate = None
        for name in sorted(new_local):
            if name.startswith(src + ".") and name[len(src) + 1 :].isdigit():
                candidate = name
                break
        if candidate is not None:
            mapping[src] = candidate
            new_local.discard(candidate)

    return mapping


def apply_layer_states(
    states: Mapping[str, Mapping[str, bool]],
    name_map: Mapping[str, str],
    keys: Sequence[str] = STATE_KEYS,
    view_layer: Optional[bpy.types.ViewLayer] = None,
) -> int:
    """Apply state dict to LayerCollections in the active (or given) view layer."""
    vl = view_layer or bpy.context.view_layer
    root = vl.layer_collection
    applied = 0

    for src_name, state in states.items():
        local_name = name_map.get(src_name)
        if not local_name:
            continue
        lc = find_layer_collection(root, local_name)
        if lc is None:
            continue
        for key in keys:
            if key not in state:
                continue
            setattr(lc, key, bool(state[key]))
        applied += 1

    return applied
