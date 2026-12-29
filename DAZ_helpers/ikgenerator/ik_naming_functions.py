from .classes_ik_definition_data import ik_definition


def get_rotate_bone_name(parent_bone_name):
    return f"{parent_bone_name}_rotate"


def get_IK_object_name(controlled_bone_name,body_part_name):
    name = f"IK_{controlled_bone_name}.{body_part_name}"
    return name

