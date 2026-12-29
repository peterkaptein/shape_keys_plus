def limit_control_distance_to_reference_bone(
    mesh_obj,
    armature,
    bone_name,
    inside_distance=0.1,
    outside_distance=1.0,
    use_inside=True,
    use_outside=True,
):
    """
    Create or update inside/outside Limit Distance constraints on a MESH object,
    targeting a BONE of an armature.

    If a constraint with the matching name already exists, its values are
    updated in place instead of creating a duplicate.

    :param mesh_obj: The mesh object to constrain
    :param armature: Armature object that owns the target bone
    :param bone_name: Name of the target bone (subtarget)
    :param inside_distance: Inner bound (mesh kept at least this far away)
    :param outside_distance: Outer bound (mesh kept at most this far away)
    :param use_inside: Create/update the INSIDE constraint
    :param use_outside: Create/update the OUTSIDE constraint
    :return: (inside_constraint, outside_constraint) — either may be None
    """

    if not bone_name:
        return

    if mesh_obj.type != "MESH":
        return
    if armature.type != "ARMATURE":
        return
    if bone_name not in armature.data.bones:
        return

    container = mesh_obj.constraints
    inside_name = "Limit Distance (Inside)"
    outside_name = "Limit Distance (Outside)"

    inside_con = None
    outside_con = None

    # --- Inside constraint: update existing or create new ---
    if use_inside:
        inside_con = container.get(inside_name)
        if inside_con is None or inside_con.type != "LIMIT_DISTANCE":
            # Remove a wrongly-typed constraint with the same name, if any
            if inside_con is not None:
                container.remove(inside_con)
            inside_con = container.new(type="LIMIT_DISTANCE")
            inside_con.name = inside_name
        # Update values (works for both new and existing)
        inside_con.target = armature
        inside_con.subtarget = bone_name
        inside_con.limit_mode = "LIMITDIST_INSIDE"
        inside_con.distance = inside_distance
        inside_con.use_transform_limit = False

    # --- Outside constraint: update existing or create new ---
    if use_outside:
        outside_con = container.get(outside_name)
        if outside_con is None or outside_con.type != "LIMIT_DISTANCE":
            if outside_con is not None:
                container.remove(outside_con)
            outside_con = container.new(type="LIMIT_DISTANCE")
            outside_con.name = outside_name
        outside_con.target = armature
        outside_con.subtarget = bone_name
        outside_con.limit_mode = "LIMITDIST_OUTSIDE"
        outside_con.distance = outside_distance
        outside_con.use_transform_limit = False

    return inside_con, outside_con


def copy_bone_constraints_to_IK_constraints(armature, bone_name):

    if not bone_name: return False

    pose_bone = armature.pose.bones.get(bone_name)
    if not pose_bone:
        return False

    lim_con = next(
        (c for c in pose_bone.constraints if c.type == "LIMIT_ROTATION"), None
    )

    if not lim_con:
        # Nothing to copy
        return False

    # Copy limit flags to IK lock flags
    pose_bone.use_ik_limit_x = lim_con.use_limit_x
    pose_bone.use_ik_limit_y = lim_con.use_limit_y
    pose_bone.use_ik_limit_z = lim_con.use_limit_z

    pose_bone.ik_min_x = lim_con.min_x
    pose_bone.ik_max_x = lim_con.max_x
    pose_bone.ik_min_y = lim_con.min_y
    pose_bone.ik_max_y = lim_con.max_y
    pose_bone.ik_min_z = lim_con.min_z
    pose_bone.ik_max_z = lim_con.max_z

    return True


def copy_IK_constraints_to_bone_constraints(armature, bone_name):
    pose_bone = armature.pose.bones.get(bone_name)
    if not pose_bone:
        return False

    lim_con = next(
        (c for c in pose_bone.constraints if c.type == "LIMIT_ROTATION"), None
    )

    if not lim_con:
        # Nothing to copy
        return False

    # Copy limit flags to IK lock flags
    lim_con.use_limit_x = pose_bone.use_ik_limit_x
    lim_con.use_limit_y = pose_bone.use_ik_limit_y
    lim_con.use_limit_z = pose_bone.use_ik_limit_z

    lim_con.min_x = pose_bone.ik_min_x
    lim_con.max_x = pose_bone.ik_max_x
    lim_con.min_y = pose_bone.ik_min_y
    lim_con.max_y = pose_bone.ik_max_y
    lim_con.min_z = pose_bone.ik_min_z
    lim_con.max_z = pose_bone.ik_max_z

    return True
