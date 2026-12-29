

from ...system.utils.blender_object_checks_functions import (
    is_rotation_x_locked,
    is_rotation_y_locked,
    is_rotation_z_locked,
)


def set_object_visibility(
    obj, show_in_front=True, hide_render=True, hide_ray_visibility=True
):
    """
    Configure viewport display and rendering visibility for an object.

    :param obj: The object to configure
    :param show_in_front: If True, object is drawn on top of other geometry in viewport
    :param hide_render: If True, object is excluded from rendering
    :param hide_ray_visibility: If True, disables all ray visibility (camera, diffuse, glossy, etc.)
    """
    # Viewport: show in front
    obj.show_in_front = show_in_front

    # Render: do not show in render
    obj.hide_render = hide_render

    # Ray visibility (Cycles and EEVEE)
    if hide_ray_visibility:
        obj.visible_camera = False
        obj.visible_diffuse = False
        obj.visible_glossy = False
        obj.visible_transmission = False
        obj.visible_volume_scatter = False
        obj.visible_shadow = False
    else:
        obj.visible_camera = True
        obj.visible_diffuse = True
        obj.visible_glossy = True
        obj.visible_transmission = True
        obj.visible_volume_scatter = True
        obj.visible_shadow = True


def copy_rotation_locks_to_ik(armature, bone_names=None):
    """
    Copies standard rotation locks (X, Y, Z) to the IK rotation locks for bones.

    :param armature: The armature object
    :param bone_names: Optional list of bone names. If None, processes ALL bones.
    :return: Number of bones updated
    """
    if armature.type != "ARMATURE":
        raise ValueError(f"{armature.name} is not an armature")

    bones = armature.pose.bones
    targets = bones if bone_names is None else [bones[name] for name in bone_names]

    updated_count = 0

    for pbone in targets:
        # Map the standard lock properties to their IK equivalents
        # lock_rotation_* controls standard FK/pose locking
        # lock_ik_* controls the IK solver's rotation locking
        pbone.lock_ik_x = is_rotation_x_locked(pbone)
        pbone.lock_ik_y = is_rotation_y_locked(pbone)
        pbone.lock_ik_z = is_rotation_z_locked(pbone)

        # Note: pbone.lock_rotation is a "W" axis for 4D rotations;
        # there is no IK equivalent (IK is 3D), so we skip it.

        updated_count += 1

    print(
        f"Copied rotation locks to IK locks for {updated_count} bone(s) on {armature.name}"
    )
    return updated_count

