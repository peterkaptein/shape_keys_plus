import bpy

def set_ik_XYZ_locks_on_bone(armature, bone_name, lock=""):
    """
    Set IK rotation locks on a bone.

    :param armature: Armature object (type 'ARMATURE')
    :param bone_name: Name of the bone (pose bone)
    :param lock: String containing any of 'X', 'Y', 'Z' (case-insensitive).
                 Any axis NOT in the string is unlocked.
                 Examples: "XYZ" (lock all), "X" (lock X only), "" (unlock all)
    :raises ValueError: if armature or bone is invalid
    """
    if armature.type != 'ARMATURE':
        raise ValueError(f"{armature.name} is not an armature")

    pbone = armature.pose.bones.get(bone_name)
    if pbone is None:
        raise KeyError(f"Bone '{bone_name}' not found in {armature.name}")

    lock = lock.upper()
    pbone.lock_ik_x = 'X' in lock
    pbone.lock_ik_y = 'Y' in lock
    pbone.lock_ik_z = 'Z' in lock

    return pbone


def findModifier(mesh_obj,modifier_name):
    return mesh_obj.modifiers.get(modifier_name)

def remove_named_modifier(mesh_obj, modifier_name):
    """
    Finds a modifier by name on the given object and deletes it from the stack.
    """
    # 1. Verify the object exists
    if not mesh_obj:
        print("Error: No object provided.")
        return False
        
    # 2. Extract the specific modifier safely using the .get() method
    modifier_to_remove = mesh_obj.modifiers.get(modifier_name)
    
    if modifier_to_remove:
        # Delete the modifier directly from the object's modifier collection
        mesh_obj.modifiers.remove(modifier_to_remove)
        print(f"Successfully removed modifier '{modifier_name}' from {mesh_obj.name}.")
        
        # Flush the changes out to the viewport scene graph layout
        bpy.context.view_layer.update()
        return True
    else:
        print(f"Notice: Modifier '{modifier_name}' not found on {mesh_obj.name}. Skipping deletion.")
        return False
   