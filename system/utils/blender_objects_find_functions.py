import bpy  # type: ignore


def resolve_object_id_to_object(id_type, name):
    """Look up an ID datablock by type and name (fallback for non-object IDs)."""
    collections = {
        'OBJECT': bpy.data.objects,
        'ARMATURE': bpy.data.armatures,
        'MESH': bpy.data.meshes,
        'SHAPEKEY': bpy.data.shape_keys,
        'KEY': bpy.data.shape_keys,
    }
    coll = collections.get(id_type)
    if coll is not None:
        return coll.get(name)
    return None

