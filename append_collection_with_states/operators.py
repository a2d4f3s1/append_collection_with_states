"""Operators wired to the side-panel state in `state.ACWS_PG_state`."""
from __future__ import annotations

import os
from typing import List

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
        return {'FINISHED'}


class ACWS_OT_append(Operator):
    """Append the selected collection while pulling View Layer states"""
    bl_idname = "acws.append"
    bl_label = "Append"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        st = context.window_manager.acws
        if not st.filepath:
            return False
        if st.collection_index < 0 or st.collection_index >= len(st.collection_items):
            return False
        if not st.view_layer_choice or st.view_layer_choice == "__none__":
            return False
        return True

    def execute(self, context):
        st = context.window_manager.acws
        fp = st.filepath
        coll_name = st.collection_items[st.collection_index].name

        encoded = st.view_layer_choice
        if "::" not in encoded:
            self.report({'ERROR'}, "Invalid view layer selection.")
            return {'CANCELLED'}
        scene_name, vl_name = encoded.split("::", 1)

        try:
            states = peek.snapshot_layer_states(fp, scene_name, vl_name)
        except Exception as e:
            self.report({'ERROR'}, f"Failed to read view layer states: {e}")
            return {'CANCELLED'}

        inner_dir = os.path.join(fp, "Collection") + os.sep
        before = set(bpy.data.collections.keys())
        try:
            bpy.ops.wm.append(
                filepath=os.path.join(inner_dir, coll_name),
                directory=inner_dir,
                filename=coll_name,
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

        applied = 0
        if states and keys:
            name_map = apply.build_name_map(states.keys(), before, after)
            applied = apply.apply_layer_states(states, name_map, keys)

        reparented = 0
        if st.auto_consolidate_cryptoasset:
            reparented = cryptoasset.consolidate(context.scene)

        parts = [f"Appended {len(new_local)} collection(s)"]
        if applied:
            parts.append(f"states applied to {applied}")
        if reparented:
            parts.append(f"CryptoAsset re-parented: {reparented}")
        self.report({'INFO'}, "; ".join(parts) + ".")
        return {'FINISHED'}


classes = (
    ACWS_OT_set_filepath,
    ACWS_OT_clear_filepath,
    ACWS_OT_append,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
