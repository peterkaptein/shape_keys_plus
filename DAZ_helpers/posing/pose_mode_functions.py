import bpy  # type: ignore

from ...system.utils.blender_refresh_functions import update_scene
from ..utils.ik_control_snap_functions import (
    bake_ik_pose_to_fk,
    snap_all_IK_children_to_ik,
)
from ..utils.selected_object_functions import make_active


def switch_to_IK_mode(armature_obj):
    print(f"Switch to IK mode: '{armature_obj.name}'")

    armature_obj.data.CWF_show_armature = True
    update_scene(armature_obj)

    snap_all_IK_children_to_ik(armature_obj)
    CWF_use_IK = armature_obj.data.CWF_use_IK
    print(f"CWF_use_IK: '{CWF_use_IK}'")
    armature_obj.data.CWF_use_IK = True
    make_active(armature_obj)

    set_object_mode(armature_obj)
    armature_obj.data.CWF_show_armature = False
    update_scene(armature_obj)


def switch_to_FK_mode(armature_obj):
    print(f"Switch to IK mode: '{armature_obj.name}'")

    armature_obj.data.CWF_show_armature = True
    update_scene(armature_obj)
    bake_ik_pose_to_fk(armature_obj)

    snap_all_IK_children_to_ik(armature_obj)
    CWF_use_IK = armature_obj.data.CWF_use_IK
    print(f"CWF_use_IK: '{CWF_use_IK}'")
    armature_obj.data.CWF_use_IK = False
    make_active(armature_obj)

    set_object_mode(armature_obj)
    update_scene(armature_obj)


def set_armature_pose_mode(armature_obj):
    """Activate the armature and switch it into Pose Mode."""
    if armature_obj.type != "ARMATURE":
        print(f"'{armature_obj.name}' is not an armature.")
        return False

    # Make it the active object
    bpy.context.view_layer.objects.active = armature_obj

    # Ensure it's selected (some operators require selection)
    armature_obj.select_set(True)

    # Switch to Pose Mode
    if bpy.context.object.mode != "POSE":
        bpy.ops.object.mode_set(mode="POSE")
    return True


def set_object_mode(armature_obj):
    """Return to Object Mode regardless of what's currently active."""
    bpy.context.view_layer.objects.active = armature_obj
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

def is_IK_mode(target_object):
    return target_object.parent.data.CWF_use_IK

