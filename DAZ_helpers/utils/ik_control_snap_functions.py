
import re

import bpy  # type: ignore
from mathutils import Matrix  # type: ignore

from ...system.utils.blender_environment_functions import keyframe_object_location, move_and_keyframe
from .selected_object_functions import make_active


def bake_ik_pose_to_fk(armature_obj):

    # Ensure the object is an armature and is active
    if not armature_obj or armature_obj.type != "ARMATURE":
        return

    make_active(armature_obj)

    # Make sure we're in Pose Mode
    if bpy.context.object.mode != "POSE":
        bpy.ops.object.mode_set(mode="POSE")

    # Select all bones so the operation applies to the whole rig
    bpy.ops.pose.select_all(action="SELECT")

    # Apply the visual transform (this "bakes" the IK result into the bones)
    bpy.ops.pose.visual_transform_apply()


def snap_all_ik_children_to_fk(armature_obj):
    """
    Finds all child objects of the armature whose names start with 'IK_' and match
    a bone name (e.g., 'IK_lHand' -> bone 'lHand'). Strips any Blender duplicate
    suffix like '.002'. Calls snap_ik_to_fk for each match.
    """
    if armature_obj.type != "ARMATURE":
        print("Object is not an armature.")
        return

    # Get bone names for quick lookup
    bone_names = {b.name for b in armature_obj.data.bones}

    # Regex: capture everything after 'IK_' and strip a trailing '.NNN'
    pattern = re.compile(r"^IK_(.+?)(?:\.\d+)?$")

    bpy.context.view_layer.update()

    matched = 0
    for child in armature_obj.children:
        match = pattern.match(child.name)
        if not child.name.startswith("IK_"):
            print("No FK controls", child.name)
            continue

        ik_object = child
        target_bone_name = match.group(1).split(".")[0]
        print("bone_name=", target_bone_name)

        if target_bone_name not in bone_names:
            print(
                f"FK object '{child.name}' -> bone '{target_bone_name}' not found, skipping."
            )
            continue

        snap_object_to_bone_tail(obj=ik_object, target_bone_name=target_bone_name)
        keyframe_object_location(ik_object)
        matched += 1
        print(f"Snapped '{child.name}' to FK bone '{target_bone_name}'.")

    print(f"Done. Snapped {matched} FK child object(s).")
    bpy.context.view_layer.update()


def snap_object_to_bone_tail(
    obj, target_bone_name, keep_rotation=True, keep_scale=True
):
 
    if obj.parent is None or obj.parent_type != "BONE":
        print(f"Object '{obj.name}' is not bone-parented.")
        return

    armature_obj = obj.parent
    if armature_obj.type != "ARMATURE":
        print("Parent is not an armature.")
        return

    parent_pbone = armature_obj.pose.bones.get(obj.parent_bone)
    target_pbone = armature_obj.pose.bones.get(target_bone_name)

    if not parent_pbone:
        print(f"Parent bone '{obj.parent_bone}' not found.")
        return
    if not target_pbone:
        print(f"Target bone '{target_bone_name}' not found.")
        return

    # World-space matrix of the parent bone (its own transform)
    parent_world = armature_obj.matrix_world @ parent_pbone.matrix

    # Bone-parented children originate at the parent bone's TAIL, not head.
    # So the local origin in world space is the parent bone's tail.
    parent_tail_world = armature_obj.matrix_world @ parent_pbone.tail

    # Target head in world space
    target_head_world = armature_obj.matrix_world @ target_pbone.tail

    # Offset from parent tail (local origin) to target head, in world space
    offset_world = target_head_world - parent_tail_world

    # Convert that offset into the parent bone's local orientation.
    # Since the local origin is the tail, we only need the rotation part
    # of parent_world to express the offset in local space.
    parent_rot = parent_world.to_quaternion()
    desired_loc = parent_rot.inverted() @ offset_world

    # Preserve or override rotation/scale
    _, ik_rot, ik_scale = obj.matrix_local.decompose()
    new_rot = ik_rot if keep_rotation else parent_rot
    new_scale = ik_scale if keep_scale else parent_world.to_scale()

    obj.matrix_local = Matrix.LocRotScale(desired_loc, new_rot, new_scale)


def snap_all_IK_children_to_ik(
    armature_obj, copy_location=True, copy_rotation=True, copy_scale=False
):
    """
    Finds all child objects of the armature whose names start with 'IK_' and match
    a bone name (e.g., 'IK_lHand' -> bone 'lHand'). Strips any Blender duplicate
    suffix like '.002'. Calls place_object_at_parent_bone_tail for each match.
    """
    if armature_obj.type != "ARMATURE":
        print("Object is not an armature.")
        return

    # Get bone names for quick lookup
    bone_names = {b.name for b in armature_obj.data.bones}

    # Regex: capture everything after 'IK_' and strip a trailing '.NNN'
    pattern = re.compile(r"^IK_(.+?)(?:\.\d+)?$")

    matched = 0
    for child in armature_obj.children:
        match = pattern.match(child.name)
        if not match:
            continue

        bone_name = match.group(1)

        if bone_name not in bone_names:
            print(
                f"FK object '{child.name}' -> bone '{bone_name}' not found, skipping."
            )
            continue

        snap_ik_object_to_fk(
            armature_obj=armature_obj,
            IK_bone_name=bone_name,
            ik_control_name=child.name,
            copy_location=copy_location,
            copy_rotation=copy_rotation,
            copy_scale=copy_scale,
        )
        keyframe_object_location(child)
        
        matched += 1
        print(f"Snapped '{child.name}' to FK bone '{bone_name}'.")

    # --- 5. Force dependency graph update so IK re-solves ---
    bpy.context.view_layer.update()
    print(f"Done. Snapped {matched} FK child object(s).")


def snap_ik_object_to_fk(
    armature_obj,
    IK_bone_name,
    ik_control_name,
    copy_location=True,
    copy_rotation=False,
    copy_scale=False,
):
    """
    Snaps an IK control bone to match the visual (post-constraint) transform of an FK bone.

    :param armature_obj: The armature object.
    :param IK_bone_name: Name of the FK bone whose final pose to read.
    :param ik_control_bone_name: Name of the IK control bone to move/rotate.
    :param copy_location: Whether to copy the FK bone's world position to the IK control.
    :param copy_rotation: Whether to copy the FK bone's world rotation to the IK control.
    :param copy_scale: Whether to copy the FK bone's world scale to the IK control.
    """
    if armature_obj.type != "ARMATURE":
        return

    bpy.context.view_layer.objects.active = armature_obj
    if bpy.context.object.mode != "POSE":
        bpy.ops.object.mode_set(mode="POSE")

    IK_pbone = armature_obj.pose.bones.get(IK_bone_name)
    ik_pbone = armature_obj.pose.bones.get(ik_control_name)

    if not IK_pbone or not ik_pbone:
        print(f"Bone not found: FK='{IK_bone_name}', IK='{ik_control_name}'")
        return

    # --- 1. Get FK bone's final world-space matrix (post-constraint) ---
    IK_world_matrix = armature_obj.matrix_world @ IK_pbone.matrix

    # Decompose into location, rotation (quaternion), scale
    IK_loc, IK_rot, IK_scale = IK_world_matrix.decompose()

    # --- 2. Get IK control bone's current world-space matrix ---
    ik_world_matrix = armature_obj.matrix_world @ ik_pbone.matrix
    ik_loc, ik_rot, ik_scale = ik_world_matrix.decompose()

    # --- 3. Build the new world matrix for the IK control ---
    new_loc = IK_loc if copy_location else ik_loc
    new_rot = IK_rot if copy_rotation else ik_rot
    new_scale = IK_scale if copy_scale else ik_scale

    new_world_matrix = Matrix.LocRotScale(new_loc, new_rot, new_scale)

    # --- 4. Convert back to armature space and assign ---
    ik_pbone.matrix = armature_obj.matrix_world.inverted() @ new_world_matrix


