import bpy

from ..utils.armature_functions import count_bones_between
from ..utils.checks_functions import is_root_bone
from .classes_ik_definition_data import ik_definition
from .ik_constraint_functions import (
    limit_control_distance_to_reference_bone,
)
from .ik_ensure_functions import (
    ensure_copy_location_constraint,
    ensure_ik_control_constraint,
    ensure_IK_control_object,
)


def remove_non_valid_controls_from_collection(
    parent_collection: bpy.types.Collection,
    proper_bone_name: str,
    body_part_name: str | None = None,
) -> list[str]:
    """
    Remove every object from `parent_collection` whose name does NOT contain
    `proper_bone_name`, optionally restricted to a specific body part.

    """
    if parent_collection is None:
        print("parent_collection must not be None")
        return None
    if not proper_bone_name:
        print("proper_bone_name must be a non-empty string")
        return None

    removed: list[str] = []

    # Snapshot because we're mutating the collection during the loop
    for obj in list(parent_collection.objects):
        obj_name = obj.name
        bp_name = obj.name.split(".")[1] or ""

        # If a body_part filter was given, only touch objects in that part
        if not proper_bone_name in obj_name and bp_name.endswith(body_part_name):
            # Remove from this collection only (object datablock survives)
            bpy.data.objects.remove(obj, do_unlink=True)
            removed.append(obj_name)

    return removed


def create_all_ik_bone_controls(
    armature,
    controlled_bone_name,
    IKCTRL_parent_bone,
    radius_bone_name,
    parent_collection: bpy.types.Collection,
    body_part: ik_definition,
):

    remove_non_valid_controls_from_collection(
        parent_collection, controlled_bone_name, body_part.body_part_name
    )

    # Create  control
    ik_control_object = ensure_IK_control_object(
        armature, controlled_bone_name, IKCTRL_parent_bone, parent_collection, body_part
    )

    # Calculate steps to control bone.
    ik_steps = count_bones_between(armature, IKCTRL_parent_bone, controlled_bone_name)
    if not ik_steps or ik_steps < 1:
        ik_steps = 1

    if "_rotate" in controlled_bone_name:
        ik_steps = 2

    body_part.completed_set = (
        controlled_bone_name
        and ik_control_object
        and radius_bone_name
        and IKCTRL_parent_bone
    )

    # Set/update base constraints
    if body_part.is_root_bone:
        ensure_copy_location_constraint(
            armature, controlled_bone_name, ik_control_object
        )
    else:
        ensure_ik_control_constraint(
            armature, controlled_bone_name, ik_control_object, chain_count=ik_steps
        )
    # set_ik_XYZ_locks_on_bone(armature, controlled_bone_name, body_part.bone_locks)
    # Limit movements of IK obj, so we do not lose it
    limit_control_distance_to_reference_bone(
        ik_control_object,
        armature,
        radius_bone_name,
        inside_distance=body_part.get_inside_distance(),
        outside_distance=body_part.get_outside_distance(),
        use_inside=True,
        use_outside=True,
    )
