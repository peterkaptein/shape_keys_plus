from dataclasses import *

import bpy

from ...system.importexport.shapekey_import_export_functions import *
from ...utils.class_registration_functions import register_class, unregister_class
from ..filesystem.file_browser_classes import (  # type: ignore
    USER_FILES_BROWSER,
)
from ..utils.checks_functions import is_armature
from ..utils.selected_object_functions import get_armature, scene_has_my_target_mesh
from ._data_functions import (
    get_ik_definitions_from_armature,
    reset_ik_definitions,
)
from .classes_ik_definition_data import *
from .classes_ik_definition_workers import ik_definition_handler


class BONE_PT_bones_ik_setup_panel(bpy.types.Panel):
    bl_label = "Bone IK setup help"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Character Workflow"
    bl_idname = "BONE_PT_bones_ik_setup_panel"

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon="PARTICLE_DATA")

    def draw(self, context):
        layout = self.layout.box()
        layout.use_property_split = True

        if not scene_has_my_target_mesh():
            layout.label(
                text="Select Target/source mesh in 'Main settings'", icon="ERROR"
            )
            return

        arm = get_armature()

        USER_FILES_BROWSER.present_filebrowser(context,layout)

        layout.operator(
            "bone.save_ik_definitions", text="Save IK Definitions", icon="FILE_TICK"
        )

        if not is_armature(arm):
            layout.label(text="Select an armature", icon="ERROR")
            return

        layout.operator("bone.reset_bone_name")
        bone_ik_settings: ik_definition_handler = get_ik_definitions_from_armature()

        layout.label(text=arm.name, icon="ARMATURE_DATA")
        box = layout.box()
        box.prop(arm.pose, "ik_solver", text="IK solver")

        if bone_ik_settings:
            bone_ik_settings.draw_inputs(layout)
        else:
            layout.label(text="No bone settings")


class BONE_OT_CopyStartBoneNameOperator(bpy.types.Operator):
    bl_idname = "bone.copy_bone_name"
    bl_label = "Select start bone curve"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    bone_name: bpy.props.StringProperty()  # type: ignore
    armature_name: bpy.props.StringProperty()  # type: ignore

    def execute(self, context):

        if not bpy.context.selected_pose_bones:
            return {"CANCELLED"}

        selected_bone = bpy.context.selected_pose_bones[0]

        armature = get_armature()

        if is_armature(armature):
            armature.data.CWF_use_IK = True

        settings = get_ik_definitions_from_armature()
        value = settings.get_var_by_name(self.bone_name)

        value.controlled_bone_name = selected_bone.name

        settings.ensure_ik_setup()
        settings.store_ik_definitions_on_armature()

        return {"FINISHED"}


class BONE_OT_ResetBoneNameOperator(bpy.types.Operator):
    bl_idname = "bone.reset_bone_name"
    bl_label = "Reset/erase definitions"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    bone_name: bpy.props.StringProperty()  # type: ignore
    armature_name: bpy.props.StringProperty()  # type: ignore

    def execute(self, context):

        reset_ik_definitions()

        return {"FINISHED"}


class BONE_OT_save_ik_definitions_Operator(bpy.types.Operator):
    bl_idname = "bone.save_ik_definitions"
    bl_label = "Save definitions"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    def execute(self, context):
        settings = get_ik_definitions_from_armature()
        settings.save_structure()

        USER_FILES_BROWSER.refresh_folders(context)

        return {"FINISHED"}


# ----------------------------------------------------------------------
# 9. Registration
# ----------------------------------------------------------------------
classes = (
    BONE_OT_CopyStartBoneNameOperator,
    BONE_PT_bones_ik_setup_panel,
    BONE_OT_ResetBoneNameOperator,
    BONE_OT_save_ik_definitions_Operator,
)


def register_bones_setup_ik_panel():
    for cls in classes:
        register_class(cls)


def unregister_bones_setup_ik_panel():
    for cls in reversed(classes):
        unregister_class(cls)
