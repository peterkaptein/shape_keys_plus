from unittest import skip

import bpy
from .. import core
from .. import memory
from ..memory import *
from ..utils import *
from ..utils.shapekey_flipping import *

class OBJECT_OT_flip_shapekey_drivers(bpy.types.Operator):
    bl_idname = 'object.flip_shapekey_drivers'
    bl_label = "Flip Shape Key Drivers (L/R)"
    bl_description = ""
    bl_options = {'REGISTER', 'UNDO'}
    
    index: bpy.props.IntProperty(options={'HIDDEN'})
    
    @classmethod
    def poll(cls, context):
        shapekey=get_active_shapekey(context)
        is_swappable = is_swappable_shapekey_name(shapekey.name) if shapekey else False
        return context.object and context.object.data.shape_keys and is_swappable
    
    def execute(self, context):
        obj = context.object
        active_key = obj.active_shape_key
        shape_keys = obj.data.shape_keys
        key_blocks = shape_keys.key_blocks
        hidden = core.utils.hide(obj)
        tree:PkTree = memory.tree

        selected_indices = core.key.get_selected_indices()

        if selected_indices:
            skip = []
            createdCopiesToSelect = []
            selectedKeys = []

            for selectedKeyIndex in selected_indices:
                if selectedKeyIndex in skip:
                    continue               
                shapeKey=key_blocks[selectedKeyIndex] 
                
                rename_shapekey_and_update_drivers(shapeKey.name)

        if not active_key:
            self.report({'ERROR'}, "No active shape key selected.")
            return {'CANCELLED'}

        rename_shapekey_and_update_drivers(obj,active_key.name)

        tree.update(clearSelections=False)

        return {'FINISHED'}


def rename_shapekey_and_update_drivers(mesh_obj, old_shapekey_name):
    """
    Finds a specific shape key by name, renames it by changing '_L_' to '_R_',
    finds its associated driver f-curve, and replaces '_L(' with '_R(' 
    in expressions and variables while fixing the internal data_path linkage.
    """
    # 1. Validation checks
    if not mesh_obj or mesh_obj.type != 'MESH':
        print("Error: Input object must be a valid mesh.")
        return False
        
    if not mesh_obj.data.shape_keys:
        print(f"Error: '{mesh_obj.name}' contains no shape keys.")
        return False
    shape_keys = mesh_obj.data.shape_keys
    key_blocks = shape_keys.key_blocks
    
    # 2. Extract the specific target shape key block
    kb = key_blocks.get(old_shapekey_name)
    if not kb:
        print(f"Error: Shape key '{old_shapekey_name}' not found on {mesh_obj.name}.")
        return False

    # Calculate the new name by substituting the tokens
    new_shapekey_name = flip_shapekey_name(old_shapekey_name)
    print(f"\nProcessing targeting for: '{old_shapekey_name}' -> '{new_shapekey_name}'")

    # 3. Handle Driver Reference Updates
    driver_updated = False
    
    if shape_keys.animation_data and shape_keys.animation_data.drivers:
        # Expected Blender animation path reference for this specific key block
        target_path_segment = f'key_blocks["{old_shapekey_name}"].value'
        new_path_segment = f'key_blocks["{new_shapekey_name}"].value'
        
        # Loop through all scene drivers looking for the one animating our shape key
        for fcurve in shape_keys.animation_data.drivers:
            if fcurve.data_path == target_path_segment:
                print(f"  [+] Found associated driver f-curve line targeting this key block.")
                
                # Step A: Update the global data path link so Blender doesn't break the connection
                fcurve.data_path = new_path_segment
                
                # Step B: Rewrite the mathematical expression string
                driver = fcurve.driver
                flip_driver_linkage(driver)
                
                driver_updated = True
                break # We found and handled the exact matched driver line, break loop

    # 4. Rename the actual Shapekey Block
    kb.name = new_shapekey_name
    print(f"  [+] Shape key block successfully renamed.")

    # 5. Flush evaluations to synchronize drivers with renamed components
    bpy.context.view_layer.update()
    
    if not driver_updated:
        print(f"  [*] Completed block rename, but no active matching driver f-curve line was found.")
        
    return True


