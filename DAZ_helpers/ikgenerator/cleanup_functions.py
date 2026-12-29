from __future__ import annotations

import bpy


def remove_orphaned_bone_constraints(
    armature: bpy.types.Object | None = None,
    *,
    check_subtarget: bool = False,
    include_object_constraints: bool = False,
) -> list[tuple[str, str, str]]:
    """
    Remove pose-bone constraints that have no valid target.

    A constraint is considered "orphaned" when:
      • con.target is None                          → always removed
      • check_subtarget=True AND con.subtarget != ""
        AND the target is an armature whose bone
        doesn't exist                               → also removed

    Args:
        armature:
            The armature object to clean. If None, every armature in the
            current blend file is processed.
        check_subtarget:
            If True, also remove constraints whose `subtarget` (bone name)
            no longer exists on the target armature. Default False (only
            removes constraints with no target object at all).
        include_object_constraints:
            If True, also scan constraints on the armature *object* itself
            (not just pose bones). Default False.

    Returns:
        A list of tuples (armature_name, bone_name_or_"<object>", constraint_name)
        for every constraint removed. Empty if nothing matched.

    Notes:
        - Must run in Object or Pose mode; pose bones don't exist in Edit Mode.
        - Uses `constraints.remove()` on a snapshot because the collection
          is live and mutating during iteration is undefined behavior.
        - "Without a parent / target object" is interpreted as
          `con.target is None`. If you meant something else (e.g. the bone
          has no parent bone), tell me and I'll adjust.
    """
    removed: list[tuple[str, str, str]] = []

    # Resolve which armatures to process
    if armature is not None:
        armatures = [armature]
    else:
        armatures = [obj for obj in bpy.data.objects if obj.type == "ARMATURE"]

    for arm_obj in armatures:
        # ── Pose-bone constraints ────────────────────────────────
        for pose_bone in arm_obj.pose.bones:
            # Snapshot the live collection
            for con in list(pose_bone.constraints):
                if _is_orphaned(con, check_subtarget):
                    name = con.name
                    pose_bone.constraints.remove(con)
                    removed.append((arm_obj.name, pose_bone.name, name))

        # ── Object-level constraints (optional) ──────────────────
        if include_object_constraints:
            for con in list(arm_obj.constraints):
                if _is_orphaned(con, check_subtarget):
                    name = con.name
                    arm_obj.constraints.remove(con)
                    removed.append((arm_obj.name, "<object>", name))

    return removed


CONST_W_TARGETS = [
    "COPY_LOCATION",
    "COPY_ROTATION",
    "COPY_SCALE",
    "DAMPED_TRACK",
    "IK",
    "LOCKED_TRACK",
    "SPLINE_IK",
    "TRACK_TO",
]


def _is_orphaned(con: bpy.types.Constraint, check_subtarget: bool) -> bool:
    """True if `con` has no target object, or (optionally) a dead subtarget."""
    # No target object at all

    if con.type in CONST_W_TARGETS and not con.target:
        return True

    # Optional: target exists but the subtarget bone doesn't
    if check_subtarget and getattr(con, "subtarget", ""):
        tgt = con.target
        if tgt.type == "ARMATURE" and con.subtarget not in tgt.data.bones:
            return True

    return False
