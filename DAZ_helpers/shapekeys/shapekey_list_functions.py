import bpy

from ... import core, memory

# ===================================================================================
# SHAPE KEY HANDLERS

def get_all_shapekeys(source_obj):
    return source_obj.data.shape_keys.key_blocks

def mute_all_shapekeys(source_obj):
    # Zero out all keys to isolate this specific key's delta calculation
    source_sks = source_obj.data.shape_keys
    original_mute_states = {sk.name: sk.mute for sk in source_sks.key_blocks}
    
    # Mute all SKs
    for sk in source_sks.key_blocks:
        sk.mute=True      

    return original_mute_states


def unmute_shape_key(mesh_obj, shape_key_name):
    """
    Finds a shape key by name on the given mesh object and unmutes it.
    """
    if not shape_key_name:
        # clothing is for G8F or no source found
        return
    
    # 1. Verify object exists and is a mesh
    if not mesh_obj or mesh_obj.type != 'MESH':
        print("Error: Provided object is not a valid mesh.")
        return False
        
    # 2. Check if the mesh has any shape keys initialized
    if not mesh_obj.data.shape_keys:
        print(f"Error: Object '{mesh_obj.name}' has no shape keys.")
        return False
        
    # 3. Find the specific shape key block by name
    key_block = mesh_obj.data.shape_keys.key_blocks.get(shape_key_name)
    
    if key_block:
        # Set mute to False to activate the shape key's deformation
        key_block.mute = False
        print(f"Successfully unmuted shape key: '{shape_key_name}' on {mesh_obj.name}")
        
        # Force Blender to update the viewport to show the change
        bpy.context.view_layer.update()
        return key_block
    else:
        print(f"Warning: Shape key '{shape_key_name}' not found on {mesh_obj.name}.")
        return None


def get_selected_key_names(source_object):
    selected = []
        
    for key in core.key.get_selected():
        if core.key.is_folder(key):
            for childName in memory.tree.getDescendantsNames(key):
                selected.append(childName)  # noqa: PERF402
        else:
            selected.append(key.name)
    
    # print("selected obj:",source_object.name)
    
    if core.key.is_folder(source_object.active_shape_key):
        for childName in memory.tree.getDescendantsNames(source_object.active_shape_key.name):
            selected.append(childName)  # noqa: PERF402
    else:
        selected.append(source_object.active_shape_key.name)

    return selected


def is_base_key(key_name):
    return key_name in ["Basis"]

def restore_shapekeys_mutestate(source_obj,original_mute_states:dict):
        # 5. RESTORATION CLEANUP: Revert every shape key back to its initial user settings
        
    source_sks = source_obj.data.shape_keys
    for sk_name_key, was_muted in original_mute_states.items():
        if not is_base_key(sk_name_key) and sk_name_key in source_sks.key_blocks:
            source_sks.key_blocks[sk_name_key].mute = was_muted


def get_non_muted_shapekeys(obj):

    nonmuted_keys=[]
    
    armature =obj.parent

    if not obj.data: return
    if not obj.type=='MESH': return
    if not armature or armature.type=="ARMATURE": return

    mesh=obj.data
    
    

    # Muted, recover from store
    for shapeKey in mesh.shape_keys.key_blocks:
        
        shape_key=mesh.shape_keys.key_blocks[shapeKey.name]
        
        if shape_key and shape_key.name !="Basic" and shape_key.mute==False:
            nonmuted_keys.append(shape_key)
                
                    
    return nonmuted_keys

def muteAllShapeKeyValues():
         
    obj = bpy.context.active_object
    armature =obj.parent


    if not obj.data: return
    if obj.type != 'MESH': return
    if armature.type != "ARMATURE": return

    mesh=obj.data
    
    

    # Muted, recover from store
    for shapeKey in mesh.shape_keys.key_blocks:
        
        shape_key=mesh.shape_keys.key_blocks[shapeKey.name]
        
        if shape_key and shape_key.name !="Basic":
            # REstore mute
            shape_key.mute=True #shapeKeyValues["mute"]
                
                    
    return
