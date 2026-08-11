"""Addon preferences for Append Collection with States."""
from __future__ import annotations

import bpy
from bpy.props import StringProperty
from bpy.types import AddonPreferences, Operator


DEFAULT_KEYWORD = "CryptoAsset"
DEFAULT_PANEL_CATEGORY = "Append with States"


def _update_panel_category(self, context):
    from . import ui
    ui.set_panel_category(self.panel_category)


class ACWS_OT_reset_cryptoasset_keyword(Operator):
    """Reset keyword to default"""
    bl_idname = "acws.reset_cryptoasset_keyword"
    bl_label = "Reset to Default"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.cryptoasset_keyword = DEFAULT_KEYWORD
        return {'FINISHED'}


class ACWS_OT_reset_panel_category(Operator):
    """Reset panel category to default"""
    bl_idname = "acws.reset_panel_category"
    bl_label = "Reset to Default"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.panel_category = DEFAULT_PANEL_CATEGORY
        return {'FINISHED'}


class ACWS_AddonPreferences(AddonPreferences):
    bl_idname = __package__

    panel_category: StringProperty(
        name="Category (N-Panel)",
        description="Tab category in the N-panel sidebar (bl_category)",
        default=DEFAULT_PANEL_CATEGORY,
        update=_update_panel_category,
    )

    cryptoasset_keyword: StringProperty(
        name="CryptoAsset Keyword",
        description=(
            "Object name keyword used to detect CryptoAsset helpers. "
            "Names containing this keyword (and matching base name before .NNN) "
            "will be re-parented under the youngest variant"
        ),
        default=DEFAULT_KEYWORD,
    )

    def draw(self, context):
        layout = self.layout

        # ── General ──────────────────────────────────────────
        box = layout.box()
        box.label(text="General", icon='WINDOW')
        split = box.split(factor=0.3, align=True)
        split.label(text="Category (N-Panel)")
        row = split.row(align=True)
        row.prop(self, "panel_category", text="")
        row.operator(
            ACWS_OT_reset_panel_category.bl_idname,
            text="",
            icon='LOOP_BACK',
        )

        # ── CryptoAsset ──────────────────────────────────────
        box = layout.box()
        box.label(text="CryptoAsset", icon='OUTLINER_OB_EMPTY')
        split = box.split(factor=0.3, align=True)
        split.label(text="Keyword")
        row = split.row(align=True)
        row.prop(self, "cryptoasset_keyword", text="")
        row.operator(
            ACWS_OT_reset_cryptoasset_keyword.bl_idname,
            text="",
            icon='LOOP_BACK',
        )


def get_keyword() -> str:
    """Read the configured keyword. Returns "" if cleared by the user."""
    try:
        prefs = bpy.context.preferences.addons[__package__].preferences
        return prefs.cryptoasset_keyword.strip()
    except (KeyError, AttributeError):
        return DEFAULT_KEYWORD


def get_panel_category() -> str:
    """Read the configured panel category. Falls back to default if empty/unavailable."""
    try:
        prefs = bpy.context.preferences.addons[__package__].preferences
        cat = prefs.panel_category.strip()
        return cat or DEFAULT_PANEL_CATEGORY
    except (KeyError, AttributeError):
        return DEFAULT_PANEL_CATEGORY


classes = (
    ACWS_OT_reset_cryptoasset_keyword,
    ACWS_OT_reset_panel_category,
    ACWS_AddonPreferences,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
