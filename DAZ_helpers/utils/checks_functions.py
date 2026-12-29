from .daz_object_type_identification_functions import (
    get_daz_base_type,
)

ROOT_BONE_SUFFIX = "_root"

IMG_EXT = {
    ".png",
    ".jpg",
    ".jpeg",
    ".bmp",
    ".tga",
    ".tif",
    ".tiff",
    ".exr",
    ".hdr",
    ".webp",
    ".gif",
    ".psd",
}

IMG_EXT_TUPLE = tuple(IMG_EXT)  # convert once


def get_root_bone_name(bone_name):
    return f"{bone_name}{ROOT_BONE_SUFFIX}"


def is_root_bone(bone_name):
    return bone_name and bone_name.endswith(ROOT_BONE_SUFFIX)


def meshes_have_same_topology(mesh1, mesh2):
    return (
        len(mesh1.data.vertices) == len(mesh2.data.vertices)
        and len(mesh1.data.edges) == len(mesh2.data.edges)
        and len(mesh1.data.polygons) == len(mesh2.data.polygons)
    )


def curves_have_matching_topology(src_curve, tgt_curve):
    """
    Curve shapekey data order depends on the spline layout.
    We require exact matching:
      - same number of splines
      - same spline types (BEZIER / NURBS / POLY)
      - same number of points per spline (bezier_points or points)
    """
    src_splines = src_curve.splines
    tgt_splines = tgt_curve.splines

    if len(src_splines) != len(tgt_splines):
        return False

    for s_src, s_tgt in zip(src_splines, tgt_splines):
        if s_src.type != s_tgt.type:
            return False

        if s_src.type == "BEZIER":
            if len(s_src.bezier_points) != len(s_tgt.bezier_points):
                return False
        else:
            if len(s_src.points) != len(s_tgt.points):
                return False

    return True


def is_armature(obj):
    if not obj:
        return False

    return obj.type == "ARMATURE" or obj.type != "MESH"


def is_mesh(obj):
    if not obj:
        return False

    return obj.type == "MESH"


def has_property(obj, my_custom_prop):
    return my_custom_prop in obj


def is_character_armature(aramture_obj):
    dazId_lowercase = aramture_obj["daz_importer"]["DazId"].lower()
    return True


def is_same_daz_base_type(target, source):
    target_type = get_daz_base_type(target)
    source_type = get_daz_base_type(source)

    if not source_type or not target_type:
        return False

    return target_type == source_type


def is_image(path):
    return path.lower().endswith(IMG_EXT_TUPLE)


def enum_has_id(enum_items, value):
    return any(item[0] == value for item in enum_items)


import bpy


def armature_has_child(armature_obj, child_name):

    return any(child.name == child_name for child in armature_obj.children)


def armature_has_child_by_name(armature_obj, child_name):

    return any(obj.name == child_name for obj in armature_obj.children_recursive)


def has_shape_key(obj, key_name):

    if obj.type != "MESH":
        return False

    if not obj.data.shape_keys:
        return False

    if key_name in obj.data.shape_keys.key_blocks:
        return obj.data.shape_keys.key_blocks.find(key_name)
