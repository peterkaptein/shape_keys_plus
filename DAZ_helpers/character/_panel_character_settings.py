import bpy

from ...memory import *
from ...utils.class_registration_functions import register_class, unregister_class
from ...system.utils.blender_ui_control_functions import create_panel
from ..utils.checks_functions import is_armature
from ..utils.selected_object_functions import get_selected_mesh
from .character_armature_functions import get_character_settings
from .classes_character_definition_data import (  # type: ignore
    character_settings,
    check_has_vars,
    register_character_settings_data,
)


# ------------------------------------------------------------------------
# UI
# ------------------------------------------------------------------------
class CharacterSettingsPanel(bpy.types.Panel):
    bl_label = "Character settings"
    bl_idname = "DAZ_PT_CharacterSettings"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"

    @classmethod
    def poll(cls, context):
        obj = get_selected_mesh()

        return obj and is_armature(obj.parent)

    def draw(self, context):

        target_object = get_selected_mesh()
        layout = self.layout.box()
        layout.use_property_split = True

        settings = get_character_settings()

        if not settings:
            layout.label(text="No shape / color properties found")
            return

        layout.label(text=target_object.name, icon="PROP_CON")
        if panel := create_panel(
            layout,
            "my_uniquppe_panel_n",
            "Joint Controlled Morphs",
            icon="BONE_DATA",
            default_closed=True,
        ):
            panel.label(text="JCM limb thickness")

            panel.prop(
                data=settings, property="JCM_val_ArmThickness", text="Arm thickness"
            )
            panel.prop(
                data=settings, property="CM_val_LegThickness", text="Leg thickness"
            )

        if panel := create_panel(
            layout,
            "my_uniqupiipe_panel_n",
            "Render - Skin / color / NM settings",
            icon="BRUSH_DATA",
            default_closed=True,
        ):
            panel.label(text="Skin settings")
            panel.prop(data=settings, property="skin_type", text="Skin type")
            panel.prop(
                data=settings,
                property="PK_skin_dark_light",
                text="Skin darker / lighter",
            )

        if panel := create_panel(
            layout,
            "my_uni00iipe_panel_n_ioo",
            "Details",
            icon="UV_VERTEXSEL",
            default_closed=True,
        ):
            panel.label(text="Normal map settings", icon="NODE_MATERIAL")
            panel.prop(
                data=settings, property="PK_NM_strength", text="Normal map strength"
            )
            panel.prop(
                data=settings, property="PK_BMP_skin_detail", text="NM Skin detail"
            )
            panel.prop(
                data=settings,
                property='["PK_NM_bodybuilder_details"]',
                text="NM Bodybuilder details",
            )

            panel.label(text="HD Mesh", icon="MOD_REMESH")
            panel.label(text="Viewport:")
            panel.prop(
                context.scene.render,
                "use_simplify",
                toggle=False,
                text="Simplify Scene / reduce subdivision",
            )
            panel.prop(
                context.scene.render, "simplify_subdivision", text="Max Subdivision"
            )

            panel.label(text="Muscles:")
            panel.prop(
                data=settings, property="HD_muscles", text="Add HD muscle definition"
            )
            panel.prop(data=settings, property="HD_muscles_strenght", text="Strength")
            panel.label(text="Veins:")

        if panel := create_panel(
            layout,
            "my_89iiiipe_panel_n_ioo",
            "Armature: Body length",
            icon="UV_VERTEXSEL",
            default_closed=True,
        ):
            panel.prop(data=settings, property="ARM_heightMeters")
            panel.prop(data=settings, property="ARM_headScale")
            panel.prop(data=settings, property="ARM_neckRelHeight")
            panel.prop(data=settings, property="ARM_relCollarLength")
            panel.prop(data=settings, property="ARM_relChestHeight")
            panel.prop(data=settings, property="ARM_relArmLength")
            panel.prop(data=settings, property="ARM_handLength")
            panel.prop(data=settings, property="ARM_relPelvisHeight")
            panel.prop(data=settings, property="ARM_relLegHeight")

        if panel := create_panel(
            layout,
            "my_uniiooiiipe_panel_n_ioo",
            "Armature: Body shape",
            icon="UV_VERTEXSEL",
            default_closed=True,
        ):
            panel.prop(
                data=settings,
                property="ARM_relWidth",
            )
            panel.prop(data=settings, property="ARM_neckRelWidth")
            panel.prop(data=settings, property="ARM_shoulderThickness")
            panel.prop(data=settings, property="ARM_armThickness")
            panel.prop(data=settings, property="ARM_wristThickness")
            panel.prop(data=settings, property="ARM_fingerWidth")
            panel.prop(data=settings, property="ARM_relPelvisWidth")
            panel.prop(data=settings, property="ARM_legThickness")

        if panel := create_panel(
            layout,
            "my_unii9e_panel_n_ioo",
            "Armature: Pectorals",
            icon="UV_VERTEXSEL",
            default_closed=True,
        ):
            panel.prop(data=settings, property="ARM_pectWidth")
            panel.prop(data=settings, property="ARM_pectLength")
            panel.prop(data=settings, property="ARM_pectDepth")


# ------------------------------------------------------------------------
# Register / Unregister
# ------------------------------------------------------------------------
classes = (CharacterSettingsPanel, character_settings)


def register_character_settings_panel():
    for cls in classes:
        register_class(cls)

    register_character_settings_data()


def unregister_character_settings_panel():
    for cls in classes:
        unregister_class(cls)
