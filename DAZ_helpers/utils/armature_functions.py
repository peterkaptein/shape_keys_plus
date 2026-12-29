

def count_bones_between(armature, parent_bone_name, target_bone_name):
    """
    Count the number of bones on the path from source to target (inclusive).

    Walks up the parent chain from the target bone until the source bone
    is reached. The count includes both the source and the target.

    :param armature: Armature object (type 'ARMATURE')
    :param source_bone_name: Name of the ancestor bone
    :param target_bone_name: Name of the descendant bone
    :return: Number of bones on the path, or None if target is not a
             descendant of source (or either bone doesn't exist)
    """
    if armature.type != 'ARMATURE':
        raise ValueError(f"{armature.name} is not an armature")

    bones = armature.data.bones
    source = bones.get(parent_bone_name)
    target = bones.get(target_bone_name)

    if source is None:
        return 1
    if target is None:
        return 1

    # Walk up from target to root, counting steps until we hit source
    count = -1
    current = target
    while current is not None:
        count += 1
        if current == source:
            return count
        current = current.parent

    # Source was never reached -> target is not a descendant of source
    return None

