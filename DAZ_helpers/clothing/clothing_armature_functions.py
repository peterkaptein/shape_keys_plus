import bpy  # type: ignore

from ..models.models_conversion_data import CLOTHING_ARMATURE_STANCE
from ..utils.checks_functions import is_armature, is_character_armature
from ..utils.daz_object_type_identification_functions import (
    identify_mesh_genesis_type,
    is_wearable_object,
)


def pose_clothing_armature(clothing_mesh):

    if not clothing_mesh or is_armature(clothing_mesh) or not is_wearable_object(clothing_mesh):
        return
    
    type=identify_mesh_genesis_type(clothing_mesh)

    if type not in CLOTHING_ARMATURE_STANCE:
        daz_importer_dict=clothing_mesh["daz_importer"]
        DazScene=""
        if "DazScene" in daz_importer_dict:
            DazScene=daz_importer_dict.get("DazScene")  
        print("Object of type ",clothing_mesh.type,"named",clothing_mesh.name,"cannot be handled pose_clothing_armature",DazScene)
        return
    
    posingdata=CLOTHING_ARMATURE_STANCE[type]
    
    armature_obj=None
    
    if clothing_mesh.parent and clothing_mesh.parent.type == 'ARMATURE':
        armature_obj = clothing_mesh.parent
    else:
        return
    
    if is_character_armature(armature_obj):
        # Already bound, no action needed
        return
    
        
    # 3. Clear existing pose rotations first to establish a clean base
    for pbone in armature_obj.pose.bones:
        pbone.rotation_mode = 'XYZ'  # Standardize rotation space
        pbone.rotation_euler = (0.0, 0.0, 0.0)
        # 4. Apply the hardcoded math constraints
    
    if posingdata:
        for bone_name, rotation_values in posingdata.items():
            if bone_name in armature_obj.pose.bones:
                pbone = armature_obj.pose.bones.get(bone_name)
                if pbone:
                    pbone.rotation_euler = rotation_values
                    print(f"Set {bone_name} rotation to: {rotation_values}")
                else:
                    print(f"Warning: Bone '{bone_name}' not found on this armature.")
        

def set_armature_modifier(mesh_obj, target_armature_obj, modifier_name=None):
    """
    Finds an Armature modifier on a mesh and changes its target object to a different armature.
    
    Parameters:
        mesh_obj (bpy.types.Object): The mesh object to modify.
        target_armature_obj (bpy.types.Object): The new armature object to link to.
        modifier_name (str, optional): The name of the specific modifier. If None, targets the first one.
    """
    # 1. Validation checks
    if not mesh_obj or mesh_obj.type != 'MESH':
        print("Error: Target object must be a valid mesh.")
        return False
        
    if not target_armature_obj or target_armature_obj.type != 'ARMATURE':
        print("Error: The new target object must be an armature.")
        return False

    if mesh_obj.parent != target_armature_obj:
        # Cache global position
        matrix_world_cache = mesh_obj.matrix_world.copy()
        
        # Setup Parent
        mesh_obj.parent = target_armature_obj
        mesh_obj.parent_type = 'OBJECT'
        
        # Reapply global position relative to the new parent space
        mesh_obj.matrix_parent_inverse = target_armature_obj.matrix_world.inverted()
        mesh_obj.matrix_world = matrix_world_cache
        print(f"Parented {mesh_obj.name} to {target_armature_obj.name}")

    # 2. Locate the Armature modifier
    arm_mod = None
    if modifier_name:
        arm_mod = mesh_obj.modifiers.get(modifier_name)
        if arm_mod and arm_mod.type != 'ARMATURE':
            print(f"Error: Modifier '{modifier_name}' exists but is a {arm_mod.type}, not an ARMATURE.")
            return False
    else:
        # Fallback: Find the first available Armature modifier in the object's stack
        arm_mod = next((m for m in mesh_obj.modifiers if m.type == 'ARMATURE'), None)

    # 3. Swap the target link if found
    if arm_mod:
        old_arm_name = arm_mod.object.name if arm_mod.object else "None"
        
        # Re-assign the object reference
        arm_mod.object = target_armature_obj
        
        print(f"Successfully switched '{mesh_obj.name}' deform target from '{old_arm_name}' to '{target_armature_obj.name}'.")
        
        # Force a refresh across the scene graph viewport layout
        bpy.context.view_layer.update()
        return True
    else:
        print(f"Error: No Armature modifier found on '{mesh_obj.name}' to retarget.")
        return False


