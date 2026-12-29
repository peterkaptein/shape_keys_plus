import bpy

from ..utils.checks_functions import has_shape_key
from ..utils.selected_object_functions import make_active


def remove_shapekey(obj, shapekey_name):
 
    shape_keys = obj.data.shape_keys
    key_blocks = shape_keys.key_blocks
    anim = shape_keys.animation_data

    if not has_shape_key(obj, shapekey_name):
        return 

    keyIndex=key_blocks.find(shapekey_name)

    if keyIndex==0:
        # skip this shape key
        return

    # Remove the driver first.
    if anim and anim.drivers:
        for fc in anim.drivers:
            if fc.data_path == f'key_blocks["{shapekey_name}"].value':
                anim.drivers.remove(fc)
    
    # Remove this shape key
    obj.active_shape_key_index = keyIndex

    prev_active=make_active(obj)
    bpy.ops.object.shape_key_remove()
    make_active(prev_active)
    
   
        