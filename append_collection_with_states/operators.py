"""Operators wired to the side-panel state in `state.ACWS_PG_state`."""
from __future__ import annotations

import os
from typing import Dict, List, Set, Tuple

import bpy
from bpy.props import StringProperty
from bpy.types import Operator

from . import apply, cryptoasset, peek, state


class ACWS_OT_set_filepath(Operator):
    """Choose the source .blend file"""
    bl_idname = "acws.set_filepath"
    bl_label = "Browse..."
    bl_options = {'REGISTER'}

    filepath: StringProperty(subtype='FILE_PATH')
    filter_glob: StringProperty(default="*.blend", options={'HIDDEN'})

    def invoke(self, context, event):
        st = context.window_manager.acws
        if st.filepath:
            self.filepath = st.filepath
        context.window_manager.fileselect_add(self)
        return {'RUNNING_MODAL'}

    def execute(self, context):
        if not self.filepath or not self.filepath.lower().endswith(".blend"):
            self.report({'WARNING'}, "Please choose a .blend file.")
            return {'CANCELLED'}
        if not os.path.isfile(self.filepath):
            self.report({'WARNING'}, "File not found.")
            return {'CANCELLED'}

        try:
            scenes, collections = peek.peek_scene_and_collection_names(self.filepath)
        except Exception as e:
            self.report({'ERROR'}, f"Failed to read .blend: {e}")
            return {'CANCELLED'}

        if not collections:
            self.report({'WARNING'}, "No collections found in the source .blend.")
            return {'CANCELLED'}

        state.clear_cache(self.filepath)
        cache = state.get_cache(self.filepath)
        cache["scenes"] = list(scenes)
        cache["collections"] = list(collections)
        cache["scene_colls"] = {}
        cache["scene_vls"] = {}

        st = context.window_manager.acws
        st.filepath = self.filepath
        st.collection_items.clear()
        for cname in collections:
            item = st.collection_items.add()
            item.name = cname
        st.collection_index = 0
        # Rebuilding the rows resets their enums, but the bulk value lives on a single
        # property: a stale int index would silently resolve to a different View Layer in
        # the new file, so it has to be re-seeded by hand.
        state.reset_bulk_choice(st)

        return {'FINISHED'}


class ACWS_OT_clear_filepath(Operator):
    """Clear current source selection"""
    bl_idname = "acws.clear_filepath"
    bl_label = "Clear"
    bl_options = {'REGISTER'}

    def execute(self, context):
        st = context.window_manager.acws
        if st.filepath:
            state.clear_cache(st.filepath)
        st.filepath = ""
        st.collection_items.clear()
        st.collection_index = -1
        state.reset_bulk_choice(st)
        return {'FINISHED'}


class ACWS_OT_apply_all_view_layers(Operator):
    """Set every checked collection to the View Layer chosen above"""
    bl_idname = "acws.apply_all_view_layers"
    bl_label = "Apply"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        st = context.window_manager.acws
        return bool(st.filepath) and any(
            item.selected for item in st.collection_items
        )

    def execute(self, context):
        st = context.window_manager.acws
        target = st.view_layer_choice
        if not target or target == "__none__":
            self.report({'WARNING'}, "No view layer to apply.")
            return {'CANCELLED'}

        updated = 0
        kept: List[str] = []
        for item in state.selected_rows(st):
            if target not in state.vl_candidates(st.filepath, item.name):
                kept.append(item.name)
                continue
            try:
                item.vl_choice = target
                updated += 1
            except TypeError:
                # Assigning an identifier the enum does not offer raises; keep the row.
                kept.append(item.name)

        label = state.label_for(target)
        for name in kept:
            self.report(
                {'WARNING'}, f"'{name}' is not in '{label}'; kept its own view layer."
            )
        self.report({'INFO'}, f"Updated {updated} collection(s).")
        return {'FINISHED'}


class ACWS_OT_reset_collection_rows(Operator):
    """Uncheck every collection and restore each row's default View Layer"""
    bl_idname = "acws.reset_collection_rows"
    bl_label = "Reset"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return bool(context.window_manager.acws.collection_items)

    def execute(self, context):
        state.reset_rows(context.window_manager.acws)
        return {'FINISHED'}


class ACWS_OT_append(Operator):
    """Append the checked collections while pulling View Layer states"""
    bl_idname = "acws.append"
    bl_label = "Append"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        st = context.window_manager.acws
        return bool(st.filepath) and any(
            item.selected for item in st.collection_items
        )

    def execute(self, context):
        st = context.window_manager.acws
        fp = st.filepath

        rows = state.selected_rows(st)
        if not rows:
            self.report({'WARNING'}, "No collection is checked.")
            return {'CANCELLED'}

        # (collection name, "scene::vl"); the value is "" when the collection sits in no
        # scene tree, i.e. there is no View Layer state to pull for it.
        plan: List[Tuple[str, str]] = [
            (item.name, state.effective_vl(st, item)) for item in rows
        ]

        snapshots: Dict[str, Dict[str, Dict[str, bool]]] = {}
        for _, encoded in plan:
            if not encoded or encoded in snapshots:
                continue
            decoded = state.decode_vl(encoded)
            if decoded is None:
                continue
            try:
                snapshots[encoded] = state.get_layer_states(fp, decoded[0], decoded[1])
            except Exception as e:
                self.report({'ERROR'}, f"Failed to read view layer states: {e}")
                return {'CANCELLED'}

        inner_dir = os.path.join(fp, "Collection") + os.sep
        before = set(bpy.data.collections.keys())
        try:
            # Everything in one call on purpose: appending the collections one by one
            # duplicates whatever they share -- a common child arrives again as ".001",
            # and so do its objects.
            bpy.ops.wm.append(
                directory=inner_dir,
                files=[{"name": name} for name, _ in plan],
                active_collection=st.opt_active_collection,
                instance_collections=st.opt_instance_collections,
                do_reuse_local_id=st.opt_reuse_local,
                set_fake=st.opt_set_fake,
            )
        except Exception as e:
            self.report({'ERROR'}, f"Append failed: {e}")
            return {'CANCELLED'}
        after = set(bpy.data.collections.keys())
        new_local = after - before

        keys: List[str] = []
        if st.pull_exclude:
            keys.append("exclude")
        if st.pull_hide_viewport:
            keys.append("hide_viewport")
        if st.pull_holdout:
            keys.append("holdout")
        if st.pull_indirect_only:
            keys.append("indirect_only")

        source_names: Set[str] = set()
        for states in snapshots.values():
            source_names |= set(states)

        applied = 0
        conflicts: Set[str] = set()
        if keys and source_names:
            name_map = apply.build_name_map(source_names, before, after)

            # Apply view layer by view layer, in row order. Rows sharing a view layer
            # share one snapshot, so only genuinely different view layers can collide;
            # for those the first row wins and the rest are reported.
            ordered: List[str] = []
            for _, encoded in plan:
                if encoded in snapshots and encoded not in ordered:
                    ordered.append(encoded)

            claimed: Set[str] = set()
            for encoded in ordered:
                fresh = {}
                for coll_name, values in snapshots[encoded].items():
                    if coll_name in claimed:
                        conflicts.add(coll_name)
                        continue
                    fresh[coll_name] = values
                claimed.update(fresh)
                applied += apply.apply_layer_states(fresh, name_map, keys)

        stateless = [name for name, encoded in plan if not encoded]

        reparented = 0
        if st.auto_consolidate_cryptoasset:
            reparented = cryptoasset.consolidate(context.scene)

        parts = [f"Appended {len(new_local)} collection(s)"]
        if applied:
            parts.append(f"states applied to {applied}")
        if conflicts:
            parts.append(f"{len(conflicts)} kept the first view layer")
        if stateless:
            parts.append(f"{len(stateless)} had no view layer")
        if reparented:
            parts.append(f"CryptoAsset re-parented: {reparented}")
        self.report({'INFO'}, "; ".join(parts) + ".")
        return {'FINISHED'}


classes = (
    ACWS_OT_set_filepath,
    ACWS_OT_clear_filepath,
    ACWS_OT_apply_all_view_layers,
    ACWS_OT_reset_collection_rows,
    ACWS_OT_append,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
