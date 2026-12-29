
def get_bone_length(armature, bone_name, use_edit_bones=False):
    """
    Calculate the length of a bone.

    :param armature: The armature object
    :param bone_name: Name of the bone
    :param use_edit_bones: If True, use edit_bones (must be in Edit Mode).
                           If False, use data.bones (works in any mode).
    :return: Length of the bone as a float
    """
    if armature.type != "ARMATURE":
        raise ValueError(f"{armature.name} is not an armature")

    if use_edit_bones:
        # Only accessible in Edit Mode
        bone = armature.data.edit_bones.get(bone_name)
        if bone is None:
            print(f"Bone '{bone_name}' not found in edit mode")
            return 0.3
        # EditBone has a direct .length property
        return bone.length
    else:
        # Accessible in Object/Pose mode
        bone = armature.data.bones.get(bone_name)
        if bone is None:
            print(f"Bone '{bone_name}' not found")
            return 0.3
        # Bone has a direct .length property
        return bone.length

