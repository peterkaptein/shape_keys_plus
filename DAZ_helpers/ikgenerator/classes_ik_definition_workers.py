
import bpy

from ...system.importexport.dataclass_import_export_data import (
    dataclass_json_import_export,
)
from ...system.utils.blender_collection_functions import ensure_nested_collection
from ...system.utils.blender_object_mode_functions import set_armature_in_rest_position
from ...system.utils.blender_ui_control_functions import create_panel
from ..utils.checks_functions import get_root_bone_name
from ..utils.ik_control_snap_functions import snap_all_ik_children_to_fk
from ..utils.selected_object_functions import get_armature
from .classes_ik_definition_data import *
from .cleanup_functions import remove_orphaned_bone_constraints
from .ik_control_generator_functions import create_all_ik_bone_controls
from .ik_ensure_functions import ensure_child_bone_local_y, ensure_child_bone_local_z
from .ik_object_proprty_functions import copy_rotation_locks_to_ik


@dataclass
class ik_definition_handler(
    dataclass_json_import_export, # Helper base class to save data 
                                  # directly to default location(s)
    head_bone_definition,
    arms_hands_bone_definition,
    legs_feet_bone_definition,
    torso_bone_definition,
    penis_bone_definition,
    pussy_bone_definition,
    chain_bone_definition,
):
    chain_bones: list[chain_bone_definition]
    arm_bones: list[arms_hands_bone_definition]

    def __init__(self):
        self.export_subfolder = "IK_setup"

        # The order of initiation determines the order 
        # in which the fields appear in the panel
        self.init_head()
        self.init_torso()
        self.init_arms_hands()
        self.init_legs_feet()

        self.init_penis()
        self.init_pussy()
        self.init_chain()

        # self.chain_bones=[chain_bone_definition()("A")]
        # self.arm_bones=[arms_hands_bone_definition("A")]

    def store_ik_definitions_on_armature(self, armature=None):
        global armature_ik_setup  # noqa: PLW0602

        if not armature:
            armature=get_armature()

        # As we store data from data-classes as JSON-files on disk 
        # we store it as json in the armature as well.
        # This reduces parser-types
        armature["armature_bone_settings_json"] = self.get_json()
        print("armature_bone_settings_json set on armature")

    def get_var_by_name(self, var_name) -> ik_definition:
        return getattr(self, var_name)

    def set_bone(self, bone_var, selected_bone_name):
        value = self.get_var_by_name(bone_var)

        value.controlled_bone_name = selected_bone_name

        self.ensure_ik_setup()

    def draw_inputs(self, layout):
        bodypart = ""
        bp_type = ""

        id = ""
        if not bpy.context.selected_pose_bones:
            layout.label(text="Select a bone in the armature")
            return

        selected_bone = bpy.context.selected_pose_bones[0]

        armature = get_armature()

        if armature and armature.type == "ARMATURE":
            layout.prop(
                armature.data, "CWF_use_IK", text="Show IK controls", toggle=False
            )

            if panel := create_panel(
                layout, "my_unique_00panel_a", "Body part(s)", default_closed=False
            ):
                panel.prop(
                    armature.data,
                    "CWF_has_body_bones",
                    text="Head, torso, libs",
                    toggle=False,
                )
                panel.prop(
                    armature.data, "CWF_has_penis_bones", text="Penis", toggle=False
                )
                panel.prop(
                    armature.data, "CWF_has_pussy_bones", text="Pussy", toggle=False
                )
                panel.prop(
                    armature.data, "CWF_has_tail_bones", text="Tail/chain", toggle=False
                )

        panel = None
        layout.label(text=f"Use bone '{selected_bone.name}' for:")
        for bone_name, bodypart in vars(self).items():
            if not self.is_visible(bodypart):
                continue

            id = id + "a"
            body_part: ik_definition = bodypart

            bp_bbm = body_part.body_subset or body_part.body_part

            if bp_bbm != bp_type:
                panel = create_panel(
                    layout, f"my_unique_panel_{id}_n", bp_bbm, default_closed=True
                )

            bp_type = bp_bbm

            if panel:
                col = panel.column(align=True)

                row = col.row(align=True)
                # row.alignment = 'LEFT'

                text = "select"
                icon = "POSE_HLT"
                if body_part.controlled_bone_name:
                    icon = "CONSTRAINT_BONE"
                    text = body_part.controlled_bone_name

                if body_part.completed_set:
                    icon = "CHECKMARK"

                op = row.operator(
                    "bone.copy_bone_name", icon=icon, text=body_part.body_part_name
                )
                op.bone_name = bone_name
                row.label(text=f" {text}")

    def get_bone_name(self, var_name):
        body_part = self.get_var_by_name(var_name)

        return body_part.controlled_bone_name

    def is_bodypart(self, body_part):
        return isinstance(body_part, ik_definition)

    def is_visible(self, body_part: ik_definition):

        # check if body_part is of type ik_definition
        # Can be string or other value
        if not isinstance(body_part, ik_definition):
            return False

        if body_part.is_body and bpy.context.object.data.CWF_has_body_bones:
            return True

        if body_part.is_penis and bpy.context.object.data.CWF_has_penis_bones:
            return True

        if body_part.is_chain and bpy.context.object.data.CWF_has_tail_bones:
            return True

        if body_part.is_pussy and bpy.context.object.data.CWF_has_pussy_bones:  # noqa: SIM103
            return True

        return False

    def ensure_ik_setup(self):
        """Executes IK-settings on the armature"""
        armature = get_armature()
        copy_rotation_locks_to_ik(armature)
        set_armature_in_rest_position(armature)

        for bodypart in vars(self).values():
            if not self.is_bodypart( bodypart):
                # skip
                continue
            
            body_part: ik_definition = bodypart

            controlled_bone_name = body_part.controlled_bone_name
            IKCTRL_parent_bone = self.get_bone_name(body_part.IKCTRL_parent_var_name)
            radius_bone_name = self.get_bone_name(body_part.radius_bone_var_name)

            if body_part.is_base_bone:
                IKCTRL_parent_bone=get_root_bone_name(controlled_bone_name)

            if not (IKCTRL_parent_bone and controlled_bone_name):
                # skip this bone: user did not complete registering required bones
                continue

            # Ensure nested collections to store controls in
            nested = ["IK controls", body_part.body_part, body_part.body_subset]
            parent_collection = ensure_nested_collection(armature, nested)

            # Assure Root node
            if body_part.is_base_bone:
                pivot_point = controlled_bone_name
                
                # Get rotation bone def
                root_bone_name = ensure_child_bone_local_y(armature, controlled_bone_name)

                rotate_bodypart=body_part.clone()
                rotate_bodypart.controlled_bone_name=root_bone_name
                rotate_bodypart.body_part_name="Hip - move"
                rotate_bodypart.is_root_bone=True

                create_all_ik_bone_controls(
                    armature,
                    root_bone_name,
                    IKCTRL_parent_bone,
                    pivot_point,
                    parent_collection,
                    rotate_bodypart,
                )

            create_all_ik_bone_controls(
                armature,
                controlled_bone_name,
                IKCTRL_parent_bone,
                radius_bone_name,
                parent_collection,
                body_part,
            )

            if body_part.has_rotationbone:
                print("Has rotation bone")
                rotation_bone_name = ensure_child_bone_local_z(
                    armature, controlled_bone_name
                )
                pivot_point = controlled_bone_name

                # Get rotation bone def
                rotate_bodypart=body_part.clone()
                rotate_bodypart.controlled_bone_name=rotation_bone_name
                rotate_bodypart.body_part_name+=" - rotate"
                rotate_bodypart.is_base_bone=body_part.is_base_bone

                create_all_ik_bone_controls(
                    armature,
                    rotation_bone_name,
                    IKCTRL_parent_bone,
                    pivot_point,
                    parent_collection,
                    rotate_bodypart,
                )
                

        remove_orphaned_bone_constraints(armature)
        snap_all_ik_children_to_fk(armature)
        copy_rotation_locks_to_ik(armature)

        for area in bpy.context.screen.areas:
            if area.type == "PROPERTIES":
                area.tag_redraw()

        # Done
