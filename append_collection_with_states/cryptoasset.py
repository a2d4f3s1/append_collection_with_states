"""Consolidate CryptoAsset helper objects after a scene append.

Detection rule:
- The object name must contain the configurable keyword (default "CryptoAsset",
  exposed in addon preferences). Strict case-sensitive substring match.
- Names are split into (base, suffix_int) by the trailing ".NNN" if any.
- Objects with identical `base` form a group. Within a group, the youngest
  (no suffix preferred, else lowest .NNN) becomes the parent; the rest are
  re-parented under it. Helpers are not deleted. World transforms preserved.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import bpy

from .prefs import get_keyword


def _split_blender_suffix(name: str) -> Tuple[str, Optional[int]]:
    """Return (base, suffix_int_or_None) per Blender's auto `.NNN` convention."""
    if "." in name:
        prefix, _, last = name.rpartition(".")
        if last.isdigit():
            return prefix, int(last)
    return name, None


def _find_helpers(
    scene: bpy.types.Scene, keyword: str
) -> Dict[str, List[Tuple[int, bpy.types.Object]]]:
    """Group helpers by base name. Each value list holds (suffix_key, obj).

    suffix_key: -1 for no suffix, else int(NNN). Sorted ascending so the
    youngest entry sits at index 0 of each list.
    """
    groups: Dict[str, List[Tuple[int, bpy.types.Object]]] = {}
    for obj in scene.objects:
        if keyword not in obj.name:
            continue
        base, suffix = _split_blender_suffix(obj.name)
        # Defensive: keyword must remain in base (not consumed by .NNN).
        if keyword not in base:
            continue
        key = -1 if suffix is None else suffix
        groups.setdefault(base, []).append((key, obj))
    for entries in groups.values():
        entries.sort(key=lambda item: (item[0], item[1].name))
    return groups


def _is_descendant(ancestor: bpy.types.Object, obj: bpy.types.Object) -> bool:
    p = obj.parent
    while p is not None:
        if p is ancestor:
            return True
        p = p.parent
    return False


def consolidate(scene: bpy.types.Scene) -> int:
    """Re-parent helpers per group. Return total count re-parented."""
    keyword = get_keyword()
    if not keyword:
        return 0
    groups = _find_helpers(scene, keyword)
    count = 0
    for entries in groups.values():
        if len(entries) < 2:
            continue
        parent = entries[0][1]
        for _, child in entries[1:]:
            if child is parent or child.parent is parent:
                continue
            if _is_descendant(child, parent):
                continue
            world = child.matrix_world.copy()
            child.parent = parent
            child.matrix_parent_inverse = parent.matrix_world.inverted()
            child.matrix_world = world
            count += 1
    return count
