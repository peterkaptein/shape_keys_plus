import bpy
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class SuspectItem:
    """Single suspect item."""

    bone_name: str
    icon: str
    label: str
    issue_type: str  # "ik_target_in_chain" | "constraint_to_child" | "mutual_constraint" | "parent_constraint_cycle"
    detail: str  # Human-readable description
    solution: str  # Suggested fix
    involved_bones: list = field(default_factory=list)
    involved_objects: list = field(default_factory=list)
    info:str=""
    controller_name:str=""
    conflict_bone_name:str=""



def _get_bone_children_recursive(armature_obj, bone_name, max_depth=10):
    """Get all descendant bones of a bone (recursive)."""
    children = set()
    bone = armature_obj.data.bones.get(bone_name)
    if not bone:
        return children

    def walk(b, depth):
        if depth > max_depth:
            return
        for child in b.children:
            children.add(child.name)
            walk(child, depth + 1)

    walk(bone, 0)
    return children


def _get_bone_parents_recursive(armature_obj, bone_name, max_depth=10):
    """Get all descendant bones of a bone (recursive)."""
    parents = []
    bone = armature_obj.data.bones.get(bone_name)
    if not bone:
        return parents

    parents.append(bone.name)

    def walk(b, depth):
        if depth >= max_depth:
            return

        parent = b.parent
        if not parent:
            return

        parents.append(parent.name)
        walk(parent, depth + 1)

    walk(bone, 0)
    return parents


def _get_constraint_targets(pose_bone):
    """Get all (target_object, target_bone) pairs referenced by constraints on a pose bone."""
    targets = []
    for c in pose_bone.constraints:
        # Most constraints have target/subtarget
        target_obj = getattr(c, "target", None)
        subtarget = getattr(c, "subtarget", None)
        if target_obj is not None:
            targets.append((target_obj, subtarget, c.type, c.name))
    return targets


def find_dependency_cycles(armature_obj):
    """
    Check armature for potential dependency cycles.

    Returns:
        list[SuspectItem]: All detected suspects, each with issue type and solution.
    """
    if armature_obj.type != "ARMATURE":
        raise ValueError("Object must be an ARMATURE")

    suspects = []
    bones = armature_obj.data.bones
    pose_bones = armature_obj.pose.bones

    # ============================================================
    # Check 1.A: IK target is within the bone's own descendant chain
    # ============================================================
    for pb in pose_bones:
        for c in pb.constraints:
            if c.type != "IK":
                continue
            target_obj = getattr(c, "target", None)
            IK_controller_bonetarget_name = getattr(c, "subtarget", None)
            if target_obj is None or IK_controller_bonetarget_name is None:
                continue

            # Only care about targets within the same armature
            if target_obj != armature_obj:
                continue

            # Get all descendants of the IK owner bone
            descendants = _get_bone_children_recursive(armature_obj, pb.name)

            if IK_controller_bonetarget_name in descendants:
                suspects.append(
                    SuspectItem(
                        bone_name=pb.name,
                        controller_name=IK_controller_bonetarget_name,
                        issue_type="ik_target_in_chain",
                        label=f"{pb.name}: IK target in IK chain",
                        icon="FILE_REFRESH",
                        detail=(
                            f"IK target '{IK_controller_bonetarget_name}' in IK chain of constraint '{c.name}' "
                            f"and is a descendant of '{pb.name}'. "
                            f"This creates a cycle: parent controls child via IK, child's position "
                            f"is fed back to parent's IK solver."
                        ),
                        solution=(
                            f"Option A: Move IK target '{IK_controller_bonetarget_name}' out of '{pb.name}'s descendant chain "
                            f"(e.g., reparent it to the root or an independent control bone). "
                            f"Option B: Use a separate unparented control bone as the IK target, "
                            f"and constraint-copy its transform to '{IK_controller_bonetarget_name}' if needed."
                        ),
                        involved_bones=[pb.name, IK_controller_bonetarget_name],
                        involved_objects=[],
                    )
                )

    # ============================================================
    # Check 1.B: IK target is child object of armature
    # ============================================================
    for pb in pose_bones:
        for c in pb.constraints:
            if c.type != "IK":
                continue

            target_obj = getattr(c, "target", None)

            if target_obj is None:
                # Report IK control without target
                suspects.append(
                    SuspectItem(
                        bone_name=pb.name,
                        controller_name="Not defined",
                        label=f"{pb.name}: no target for IK controller",
                        issue_type="ik_target_not_defined",
                        icon="TRACKING_CLEAR_FORWARDS",
                        detail=(f"No target defined for IK constraint '{c.name}'. "),
                        solution=(
                            f"Option A: Remove IK constraint from '{pb.name}' (cleanup). "
                            f"Option B: Add a target to the IK constraint."
                        ),
                        involved_bones=[pb.name],
                        involved_objects=[],
                    )
                )
                continue

            # Ignore bones and other non-mesh objects
            if target_obj.type != "MESH":
                continue

            IK_controller_bonetarget_name = getattr(target_obj, "parent_bone", None)
            parent_chain_length = (
                c.chain_count - 1
            )  # Chain length position 1 is the pose-bone itself

            if parent_chain_length < 0:
                suspects.append(
                    SuspectItem(
                        bone_name=pb.name,
                        label=f"{pb.name}: IK Chain-length is zero",
                        issue_type="ik_chain_zero",
                        icon="CON_LOCLIKE",
                        detail=(
                            f"IK chain-lenght is zero on Bone '{pb.name}' for IK contoller '{c.name}'. "
                            f"This affects the entire chain, and gives unpredictable results."
                        ),
                        solution=(
                            "Strongly recommended: Set the chain length to a value of 1 or higher."
                        ),
                        involved_bones=[pb.name],
                        involved_objects=[target_obj.name],
                    )
                )

            # Get all descendants of the IK owner bone
            parent_chain = _get_bone_parents_recursive(
                armature_obj, pb.name, max_depth=parent_chain_length
            )

            if IK_controller_bonetarget_name in parent_chain:
                parent_chain_index = parent_chain.index(IK_controller_bonetarget_name)

                if parent_chain_index < parent_chain_length:
                    suspects.append(
                        SuspectItem(
                            bone_name=pb.name,
                            controller_name=target_obj.name,
                            label=f"{pb.name}: IK controller on IK chain",
                            icon="CON_LOCLIKE",
                            issue_type="ik_chain_too_long",
                            detail=(
                                f"IK chain length is {parent_chain_length + 1} and IK controller is on position {parent_chain_index + 1}. "
                                f"This creates unpredicable behavior, as the IK controller will move itself as well. "
                            ),
                            solution=(
                                f"Recommended: Make the IK chain shorter than {parent_chain_index + 1} "
                                f"on IK constraint '{c.name}'."
                            ),
                            involved_bones=[pb.name],
                            involved_objects=[target_obj.name],
                        )
                    )

            # Get all descendants of the IK owner bone
            descendants = _get_bone_children_recursive(armature_obj, pb.name)

            if IK_controller_bonetarget_name in descendants:
                suspects.append(
                    SuspectItem(
                        bone_name=pb.name,
                        controller_name=target_obj.name,
                        issue_type="ik_target_is_descendent",
                        label=f"{pb.name}: IK target is descendant",
                        icon="CON_FLOOR",
                        detail=(
                            f"IK target '{target_obj.name}' is a descendant of bone '{pb.name}'. "
                            f"This creates a cycle: parent controls child via IK, child's position "
                            f"is fed back to parent's IK solver."
                        ),
                        solution=(
                            f"Option A: Move IK target '{target_obj.name}' out of '{pb.name}'s descendant chain "
                            f"(e.g., reparent it to the root or an independent control bone). "
                            f"Option B: Use a separate unparented control bone as the IK target, "
                            f"and constraint-copy its transform to '{target_obj.name}' if needed."
                        ),
                        involved_bones=[pb.name],
                        involved_objects=[target_obj.name],
                    )
                )

    # ============================================================
    # Check 2: Constraint target is a direct child of the owner
    # ============================================================
    for pb in pose_bones:
        direct_children = (
            {child.name for child in bones[pb.name].children}
            if pb.name in bones
            else set()
        )
        for (
            target_obj,
            IK_controller_bonetarget_name,
            ctype,
            cname,
        ) in _get_constraint_targets(pb):
            if target_obj != armature_obj or IK_controller_bonetarget_name is None:
                continue
            if IK_controller_bonetarget_name in direct_children:
                suspects.append(
                    SuspectItem(
                        bone_name=pb.name,
                        controller_name=IK_controller_bonetarget_name,
                        label=f"{pb.name}: IK controller is its own child",
                        icon="CON_FLOOR",
                        issue_type="constraint_to_child",
                        detail=(
                            f"Constraint '{cname}' ({ctype}) targets a "
                            f"direct child: '{IK_controller_bonetarget_name}'. The parent tries to follow the child while "
                            f"the child is moved by the parent."
                        ),
                        solution=(
                            f"Reparent '{IK_controller_bonetarget_name}' to a bone that is NOT '{pb.name}' "
                            f"(e.g., the armature root), or remove/disable the constraint on '{pb.name}'."
                        ),
                        involved_bones=[pb.name, IK_controller_bonetarget_name],
                        involved_objects=[],
                    )
                )

    # ============================================================
    # Check 3: Mutual constraints between two bones
    # ============================================================
    # Build constraint reference map: owner -> set of target bones
    ref_map = {}
    for pb in pose_bones:
        targets = set()
        for (
            target_obj,
            IK_controller_bonetarget_name,
            ctype,
            cname,
        ) in _get_constraint_targets(pb):
            if target_obj == armature_obj and IK_controller_bonetarget_name:
                targets.add(IK_controller_bonetarget_name)
        if targets:
            ref_map[pb.name] = targets

    checked_pairs = set()
    for bone_a, targets_a in ref_map.items():
        for bone_b in targets_a:
            if bone_b in ref_map and bone_a in ref_map[bone_b]:
                pair = tuple(sorted([bone_a, bone_b]))
                if pair in checked_pairs:
                    continue
                checked_pairs.add(pair)
                suspects.append(
                    SuspectItem(
                        bone_name=bone_a,
                        conflict_bone_name=bone_b,
                        issue_type="mutual_constraint",
                        label=f"{pb.name}: Mutual constraint cycle",
                        icon="CONSTRAINT_BONE",
                        detail=(
                            f"Bones '{bone_a}' and '{bone_b}' mutually constrain each other "
                            f"(each targets the other via constraints). This is a direct cycle."
                        ),
                        solution=(
                            "Break the mutual reference: remove one direction of constraint, "
                            "or introduce an independent control bone that both reference instead."
                        ),
                        involved_bones=[bone_a, bone_b],
                        involved_objects=[],
                    )
                )

    # ============================================================
    # Check 4: Parent-child + constraint back-reference (generalized)
    # ============================================================
    # For each bone, check if any constraint target is an ancestor of the owner.
    # If parent -> child (parent relation) and child -> parent (constraint),
    # this forms a cycle.
    for pb in pose_bones:
        ancestors = set()
        bone = bones.get(pb.name)
        if bone:
            parent = bone.parent
            while parent:
                ancestors.add(parent.name)
                parent = parent.parent

        for (
            target_obj,
            IK_controller_bonetarget_name,
            ctype,
            cname,
        ) in _get_constraint_targets(pb):
            if target_obj != armature_obj or IK_controller_bonetarget_name is None:
                continue
            if IK_controller_bonetarget_name in ancestors:
                # This is not always a cycle — e.g., a child bone using a constraint
                # to track its parent is normal. But if the parent ALSO has a constraint
                # pointing back (directly or indirectly) to this child, it IS a cycle.
                # We flag it as a "potential" issue for user review.
                parent_constraints = ref_map.get(IK_controller_bonetarget_name, set())
                if pb.name in parent_constraints or any(
                    pb.name in _get_bone_children_recursive(armature_obj, t)
                    for t in parent_constraints
                ):
                    suspects.append(
                        SuspectItem(
                            bone_name=pb.name,
                            controller_name=IK_controller_bonetarget_name,
                            label=f"{pb.name}: Parent-child + constraint cycle",
                            icon="FILE_REFRESH",
                            issue_type="parent_constraint_cycle",
                            detail=(
                                f"Constraint '{cname}' ({ctype}) targets "
                                f"ancestor '{IK_controller_bonetarget_name}', AND '{IK_controller_bonetarget_name}' (or its descendants) "
                                f"references '{pb.name}' back via constraint. Combined with the "
                                f"parent-child relationship, this forms a cycle."
                            ),
                            solution=(
                                f"Remove the constraint on '{IK_controller_bonetarget_name}' that references '{pb.name}', "
                                f"or break the parent-child link between them."
                            ),
                            involved_bones=[pb.name, IK_controller_bonetarget_name],
                            involved_objects=[],
                        )
                    )

    return suspects


def find_dependency_warnings(armature_obj):
    """
    Check armature for potential dependency cycles.

    Returns:
        list[SuspectItem]: All detected suspects, each with issue type and solution.
    """
    if armature_obj.type != "ARMATURE":
        raise ValueError("Object must be an ARMATURE")

    suspects = []
    pose_bones = armature_obj.pose.bones

    # ============================================================
    # Check 1: IK target is child object of armature
    # ============================================================
    for pb in pose_bones:
        for c in pb.constraints:
            if c.type != "IK":
                continue

            target_obj = getattr(c, "target", None)

            if target_obj is None:
                # Report IK control without target
                suspects.append(
                    SuspectItem(
                        bone_name=pb.name,
                        controller_name="Not defined",
                        label=f"{pb.name}: no target for IK controller",
                        issue_type="ik_target_not_defined",
                        icon="TRACKING_CLEAR_BACKWARDS",
                        detail=(f"No target defined for IK constraint '{c.name}'. "),
                        solution=(
                            f"Option A: Remove IK constraint from '{pb.name}' (cleanup). "
                            f"Option B: Add a target to the IK constraint."
                        ),
                        involved_bones=[pb.name],
                        involved_objects=[],
                    )
                )
                continue

            # Ignore bones and other non-mesh objects
            if (
                target_obj.type == "MESH"
                and target_obj.parent
                and target_obj.parent_type == "BONE"
            ):
                parent_bone = getattr(target_obj, "parent_bone", None)

                if not parent_bone:
                    suspects.append(
                        SuspectItem(
                            bone_name=pb.name,
                            controller_name=target_obj.name,
                            label=f"{target_obj.name}: Parented to undefined bone",
                            issue_type="ik_controller_parented_to_unedifend_bone",
                            icon="TRACKING_CLEAR_BACKWARDS",
                            detail=(
                                f"IK controller '{target_obj.name}' is parented to undefined bone. "
                            ),
                            solution=(
                                f"Option A: Unparent '{target_obj.name}' completely if no parent is needed. "
                                f"Option B: Parent it to a bone, or an object if parenting is wanted. "
                            ),
                            involved_bones=[],
                            involved_objects=[target_obj.name],
                        )
                    )
                else:
                    suspects.append(
                        SuspectItem(
                            bone_name=pb.name,
                            controller_name=target_obj.name,
                            label=f"{target_obj.name}: Controller parented to a bone",
                            issue_type="ik_controller_parented_to_bone",
                            icon="TRACKING_BACKWARDS",
                            detail=(
                                f"IK control '{target_obj.name}' is parented to Bone '{parent_bone}'. This leads to a Blender: 'Dependency cycle detected' warning. "
                            ),
                            info=(
                                "This is not a direct problem, but CAN lead to jittery behavior in the armature. "
                                "Examples of useful and or wanted parenting: hands, fingers, feet, toes. "
                            ),
                            solution=(
                                "Unparent the IK controller from the bone if there is no need for it to move with a bone in the armature. "
                            ),
                            involved_bones=[pb.name],
                            involved_objects=[target_obj.name],
                        )
                    )

    return suspects


def trigger_and_capture_cycles(armature_obj):
    """
    Trigger dependency graph evaluation and check for cycles.
    Note: This does NOT return the console output directly — Python cannot
    intercept Blender's internal warning output. Use this to trigger evaluation
    and then check the console/system logs manually.

    A more reliable approach: save the file, open in background mode, and
    parse stdout. See: [citation:1] R.cycle_check()
    """
    # Force evaluation
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    # Check if armature has valid evaluation
    eval_obj = armature_obj.evaluated_get(depsgraph)
    if eval_obj is None:
        return False
    return True
