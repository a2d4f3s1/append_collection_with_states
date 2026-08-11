"""3D View N-panel: Append with States."""
from __future__ import annotations

import os

import bpy
from bpy.types import Panel, UIList

from . import state


class ACWS_UL_collections(UIList):
    bl_idname = "ACWS_UL_collections"

    def draw_item(
        self, context, layout, data, item, icon, active_data, active_propname, index
    ):
        st = context.window_manager.acws
        candidates = state.vl_candidates(st.filepath, item.name)

        row = layout.row(align=True)
        row.prop(item, "selected", text="")

        name_col = row.column()
        name_col.scale_x = 1.2
        name_col.active = item.selected
        name_col.label(text=item.name, icon='OUTLINER_COLLECTION')

        # Column widths are tuned with scale_x only; split() is avoided because its factor
        # behaves counter-intuitively for this kind of row.
        vl_col = row.column()
        vl_col.scale_x = 1.6
        # Nothing to choose with zero or one candidate. The widget stays (so the column
        # does not jump) but is greyed out; a collection outside every scene tree shows
        # the "(no view layer)" fallback item.
        vl_col.enabled = item.selected and len(candidates) > 1
        vl_col.prop(item, "vl_choice", text="")


class ACWS_PT_panel(Panel):
    bl_idname = "ACWS_PT_panel"
    bl_label = "Append Collection with States"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Append with States"

    def draw(self, context):
        st = context.window_manager.acws
        layout = self.layout

        # ── Source ────────────────────────────────────────────
        box = layout.box()
        box.label(text="Source", icon='FILE_BLEND')
        row = box.row(align=True)
        row.operator("acws.set_filepath", text="Browse...", icon='FILEBROWSER')
        if st.filepath:
            row.operator("acws.clear_filepath", text="", icon='X')
        box.label(text=os.path.basename(st.filepath) if st.filepath else "(none)")

        # ── Collections ───────────────────────────────────────
        box = layout.box()
        box.label(text="Collections", icon='OUTLINER_COLLECTION')
        if not st.filepath:
            box.label(text="Choose a .blend first", icon='INFO')
        elif not st.collection_items:
            box.label(text="No collections found", icon='INFO')
        else:
            box.template_list(
                ACWS_UL_collections.bl_idname, "",
                st, "collection_items",
                st, "collection_index",
                rows=8,
            )
            box.label(text="Change All View Layer", icon='RENDERLAYERS')
            # scale_x multiplies the equal share a row hands each child, so widths are
            # gained by scaling the element that needs room *up* -- scaling the others
            # down only feeds the dropdown and starves the icon button.
            row = box.row(align=True)
            vl_row = row.row(align=True)
            vl_row.scale_x = 2.4
            vl_row.prop(st, "view_layer_choice", text="")
            # The verb rides on the button itself: an icon-only Apply was unreadable.
            row.operator("acws.apply_all_view_layers", text="Apply")
            row.operator("acws.reset_collection_rows", text="", icon='LOOP_BACK')

        # ── Pull States (collapsible, default open) ───────────
        box = layout.box()
        row = box.row()
        row.prop(
            st, "show_pull_states",
            icon='TRIA_DOWN' if st.show_pull_states else 'TRIA_RIGHT',
            text="Pull States",
            emboss=False,
        )
        if st.show_pull_states:
            col = box.column(align=True)
            col.prop(st, "pull_exclude")
            col.prop(st, "pull_hide_viewport")
            col.prop(st, "pull_holdout")
            col.prop(st, "pull_indirect_only")

        # ── Append Options (collapsible, default closed) ──────
        box = layout.box()
        row = box.row()
        row.prop(
            st, "show_append_options",
            icon='TRIA_DOWN' if st.show_append_options else 'TRIA_RIGHT',
            text="Append Options",
            emboss=False,
        )
        if st.show_append_options:
            col = box.column(align=True)
            col.prop(st, "opt_active_collection")
            col.prop(st, "opt_instance_collections")
            col.prop(st, "opt_reuse_local")
            col.prop(st, "opt_set_fake")

        # ── Append button ─────────────────────────────────────
        layout.separator()
        ready = bool(st.filepath) and any(
            item.selected for item in st.collection_items
        )
        row = layout.row()
        row.scale_y = 1.5
        row.enabled = ready
        row.operator("acws.append", text="Append", icon='APPEND_BLEND')

        # ── Post-append helpers ───────────────────────────────
        notice = layout.box()
        row = notice.row(align=True)
        row.prop(st, "auto_consolidate_cryptoasset", text="")
        sub = row.row()
        sub.active = False
        sub.label(text="Auto-parent CryptoAsset.NNN")


classes = (
    ACWS_UL_collections,
    ACWS_PT_panel,
)


_panel_registered = False


def set_panel_category(category: str):
    """Re-register ACWS_PT_panel under a new N-panel category."""
    from .prefs import DEFAULT_PANEL_CATEGORY
    cat = (category or "").strip() or DEFAULT_PANEL_CATEGORY
    if not _panel_registered:
        ACWS_PT_panel.bl_category = cat
        return
    if ACWS_PT_panel.bl_category == cat:
        return
    try:
        bpy.utils.unregister_class(ACWS_PT_panel)
    except RuntimeError:
        pass
    ACWS_PT_panel.bl_category = cat
    bpy.utils.register_class(ACWS_PT_panel)


def register():
    global _panel_registered
    from . import prefs
    ACWS_PT_panel.bl_category = prefs.get_panel_category()
    for cls in classes:
        bpy.utils.register_class(cls)
    _panel_registered = True


def unregister():
    global _panel_registered
    _panel_registered = False
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
