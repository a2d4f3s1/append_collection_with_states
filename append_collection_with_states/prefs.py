"""Addon preferences for Append Collection with States."""
from __future__ import annotations

import bpy
from bpy.props import StringProperty
from bpy.types import AddonPreferences, Operator


DEFAULT_KEYWORD = "CryptoAsset"


class ACWS_OT_reset_cryptoasset_keyword(Operator):
    """Reset keyword to default"""
    bl_idname = "acws.reset_cryptoasset_keyword"
    bl_label = "Reset to Default"
    bl_options = {'REGISTER', 'INTERNAL'}

    def execute(self, context):
        prefs = context.preferences.addons[__package__].preferences
        prefs.cryptoasset_keyword = DEFAULT_KEYWORD
        return {'FINISHED'}


class ACWS_AddonPreferences(AddonPreferences):
    bl_idname = __package__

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
        row = layout.row(align=True)
        row.prop(self, "cryptoasset_keyword")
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


classes = (
    ACWS_OT_reset_cryptoasset_keyword,
    ACWS_AddonPreferences,
)


def register():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
