

def get_shapekey_by_name(mesh_obj,shape_key_name):
    return  mesh_obj.data.shape_keys.key_blocks.get(shape_key_name)

def ensure_shapekeys(obj):
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis", from_mix=False)


import bpy


def select_shape_key(obj,shape_key: bpy.types.ShapeKey, *, extend: bool = False) -> bool:

    if shape_key is None:
        return False

    # Walk up: ShapeKey → Key (the shape_keys container) → owning Mesh/ID
    key_container = shape_key.id_data           # the bpy.types.Key datablock
    if not isinstance(key_container, bpy.types.Key):
        return False

    keys = key_container.key_blocks
    idx = keys.find(shape_key.name)
    if idx < 0:
        return False
    

    # Set the active index on the Key container (this is what Blender's
    # Shape Keys panel uses to highlight the row)
    obj.active_shape_key_index = idx

    # Also sync the Object-level alias if it exists (compat, and what some
    # panels read)
    owner = key_container.user          # the ID that owns this Key, usually the Mesh
    if owner is not None and hasattr(owner, "active_shape_key_index"):
        owner.active_shape_key_index = idx

    # Optional: set the native `select` flag for multi-select on 5.1+
    if extend and hasattr(shape_key, "select"):
        shape_key.select = True

    return True