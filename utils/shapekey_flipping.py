from .. import core, memory
from ..core.key import *
from ..memory import PkTree, TreeNode
from .shapekey_flipping import *


def remove_suffix_from_name(name):

    # Split from the right exactly 1 time at the last period, and keep the first part
    clean_text = name.rsplit('.', 1)[0]

    return clean_text;

def get_active_shapekey(context):
    obj = context.object
    active_key = obj.active_shape_key
    return active_key

def is_swappable_shapekey_name(shapekey_name):
    """
    Determines if a given shape key name is eligible for swapping based on naming conventions.
    Returns True if the name contains '_L_' or '_R_' indicating it can be flipped.
    """
    return "_L_" in shapekey_name or "_R_" in shapekey_name or "_L." in shapekey_name or "_R." in shapekey_name or shapekey_name.endswith(("L", "R")) or shapekey_name.startswith(("L", "R"))


def flip_driver_linkage(driver):
    """
    Updates the driver expression and variable targets to reflect the new shape key name.
    Replaces '_L(' with '_R(' in expressions and variable data paths.
    """
    
    for var in driver.variables:
        for target in var.targets:
            if target.data_path and "_L(" in target.data_path:
                old_dp = target.data_path
                target.data_path = target.data_path.replace("_L(", "_R(")
                print(f"    - Updated variable target: '{old_dp}' -> '{target.data_path}'")

            elif target.data_path and "_R(" in target.data_path:
                old_dp = target.data_path
                target.data_path = target.data_path.replace("_R(", "_L(")
                print(f"    - Updated variable target: '{old_dp}' -> '{target.data_path}'")



def flip_shapekey_name(shapekey_name):
    """
    Flips the shape key name from left to right or vice versa based on naming conventions.
    If the name contains '_L_', it will be replaced with '_R_' and vice versa.
    """
    if "_L_" in shapekey_name:
        return shapekey_name.replace("_L_", "_R_")
    elif "_R_" in shapekey_name:
        return shapekey_name.replace("_R_", "_L_")
    elif "_L." in shapekey_name:
        return shapekey_name.replace("_L.", "_R.")
    elif "_R." in shapekey_name:
        return shapekey_name.replace("_R.", "_L.")
    elif shapekey_name.startswith("R"):
        return "L" + shapekey_name[1:]
    elif shapekey_name.startswith("L"):
        return "R" + shapekey_name[1:] 
    elif shapekey_name.endswith("L"):
        return shapekey_name[:-1] + "R"
    elif shapekey_name.endswith("R"):
        return shapekey_name[:-1] + "L" 
    else:
        return shapekey_name  # No change if neither token is present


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
    new_shapekey_name = remove_suffix_from_name(flip_shapekey_name(old_shapekey_name))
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


def remove_shapekeys_with_base_name(mesh_obj, base_name, tree:PkTree):

    tree = memory.tree

    base_name = remove_suffix_from_name(base_name)  # Ensure we are working with the base name without suffixes

    if not mesh_obj or mesh_obj.type != 'MESH':
        print("Error: Input object must be a valid mesh.")
        return
    
    if not mesh_obj.data.shape_keys:
        print(f"Error: '{mesh_obj.name}' contains no shape keys.")
        return
    
    keys_to_remove = get_shapekeys_with_base_name(mesh_obj, base_name)
    
    for kb in keys_to_remove:
        print(f"Removing shape key: {kb.name}")

        # From tree
        treeNode:TreeNode=tree.getNodeByName(kb.name)
        treeNode.remove()

        # From mesh
        remove_shapekey(kb.name, mesh_obj)


def remove_shapekey(name, obj):
    key_blocks = obj.data.shape_keys.key_blocks
    if not name in key_blocks:
        return
    
    index = key_blocks.find(name)
    shape_keys = obj.data.shape_keys
    anim = shape_keys.animation_data

    obj.active_shape_key_index = key_blocks.find(name) + core.folder.get_capacity(key_blocks[name])
    
    for key in reversed([key_blocks[index]] + core.folder.get_children(key_blocks[index])):
        # Remove the driver first.
        if anim and anim.drivers:
            for fc in anim.drivers:
                if fc.data_path == "key_blocks[\"%s\"].value" % key.name:
                    anim.drivers.remove(fc)
        
        bpy.ops.object.shape_key_remove()

def mark_shapekeys_as_old(mesh_obj, base_name):
    """
    Removes all shape keys from the given mesh object that contain the specified base name.
    
    Parameters:
        mesh_obj (bpy.types.Object): The mesh object from which to remove shape keys.
        base_name (str): The base name to match against shape key names for removal.
    """

    base_name = remove_suffix_from_name(base_name)  # Ensure we are working with the base name without suffixes
    print(f"Renaming {base_name} to {base_name}_old")
    keys_to_rename = get_shapekeys_with_base_name(mesh_obj, base_name)
    
    for kb in keys_to_rename:
       
        kb.name=f"{kb.name}_old"

        kb.mute=True

def get_shapekeys_with_base_name(mesh_obj, base_name):
    """
    Removes all shape keys from the given mesh object that contain the specified base name.
    
    Parameters:
        mesh_obj (bpy.types.Object): The mesh object from which to remove shape keys.
        base_name (str): The base name to match against shape key names for removal.
    """
    base_name = remove_suffix_from_name(base_name)  # Ensure we are working with the base name without suffixes

    if not mesh_obj or mesh_obj.type != 'MESH':
        print("Error: Input object must be a valid mesh.")
        return
    
    if not mesh_obj.data.shape_keys:
        print(f"Error: '{mesh_obj.name}' contains no shape keys.")
        return
    
    key_blocks = mesh_obj.data.shape_keys.key_blocks
    keys_with_basename = [kb for kb in key_blocks if base_name in kb.name]
    
    return keys_with_basename

def copy_mirror_topology(self,context, add_to_copies_folder=True, replacecopies=False):
    obj = context.object
    key_blocks = obj.data.shape_keys.key_blocks
    original_index = obj.active_shape_key_index

    tree:PkTree = memory.tree

    print("copy_mirror_topology called with parameters:")
    print(f"add_to_copies_folder={add_to_copies_folder}, replacecopies={replacecopies}")

    selected_shapekey_names = set()
    
    if self.select:
        for flipped_key in core.key.get_selected():
            if core.key.is_folder(flipped_key):
                for childName in tree.getAncestryNames(flipped_key):
                    selected_shapekey_names.add(childName)
            else:
                selected_shapekey_names.add(flipped_key.name)
    else:
        if core.key.is_folder(obj.active_shape_key):
            for childName in tree.getAncestryNames(obj.active_shape_key):
                selected_shapekey_names.add(childName)
        else:
            selected_shapekey_names.add(obj.active_shape_key.name)
    
    # Mirror the nodes
    for shapekey_name in selected_shapekey_names:

        shapeKey = key_blocks[shapekey_name]
        obj.active_shape_key_index = key_blocks.find(shapekey_name)
        
        newShapeKey_with_old_name = core.key.copy(shapeKey, MIRROR_USE_TOPOLOGY)  

        # soruce treennewShapeKeyode, to ensure entrypoint for tree
        item_treenode:TreeNode=tree.getNodeByName(shapekey_name)
        flipped_name=flip_shapekey_name(newShapeKey_with_old_name.name)
        flipped_base_name=remove_suffix_from_name(flipped_name)

        # Check
        item_added_to_tree=False

        # Try proper naming and handling of copies
        if is_swappable_shapekey_name(shapekey_name):
            print(f"Removing shape key copies of '{shapekey_name}' with topology mirroring.")

            # Get all copies with same basename 
            keys_with_flipped_basename = get_shapekeys_with_base_name(obj, flipped_base_name)

            # Get node in tree and add new shapekey in their folder
            if keys_with_flipped_basename:
                if add_to_copies_folder:
                    # Take first key and get tree node
                    flipped_key=keys_with_flipped_basename[0]
                    flipped_item_treenode=tree.getNodeByName(flipped_key.name) or item_treenode # failsafe
                    
                    # Add new key as sibling in same folder
                    flipped_item_treenode.addShapeKeyAsSibling(newShapeKey_with_old_name)
                    item_added_to_tree=True
                else:
                    # Add as sibling in same folder
                    item_treenode.addShapeKeyAsSibling(newShapeKey_with_old_name)
                    item_added_to_tree=True


        else: # not swappable,
            # Add as sibling in same folder
            item_treenode.addShapeKeyAsSibling(newShapeKey_with_old_name)
            item_added_to_tree=True


        if not item_added_to_tree: # failsafe
            item_treenode.addShapeKeyAsSibling(newShapeKey_with_old_name) 

        # Handle old copies
        if replacecopies:
            remove_shapekeys_with_base_name(obj, flipped_base_name, tree)
        else:
            mark_shapekeys_as_old(obj, flipped_base_name)

        # Reaname the mirrored shape key and update its drivers
        rename_shapekey_and_update_drivers(obj, newShapeKey_with_old_name.name)

    # Update all references in tree
    tree.update(clearSelections=False)
    obj.active_shape_key_index = original_index
        