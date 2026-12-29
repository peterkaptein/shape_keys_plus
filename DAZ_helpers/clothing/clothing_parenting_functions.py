import bpy

from ...system.utils.blender_collection_functions import (
    add_object_to_collection,
    ensure_nested_collection,
)
from ...system.utils.blender_vertex_group_functions import transfer_vertex_weights
from ..models.models_conversion_data import BAKED_POSE
from ..shapekeys.shapekey_baking_functions import bake_bodyshape_to_shapekey  # type: ignore
from ..utils.selected_object_functions import (
    getClothingMeshes,
    getGenesisMesh,
)
from ..utils.shapekey_functions import get_shapekey_by_name
from .clothing_wrap_functions import (
    wrap_and_bind_clothing_around_character,
)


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



def bindClothingToCharacter():
    clothingItems = getClothingMeshes()
    character_obj = getGenesisMesh()

    # Bind deformer to clotinng mesh.
    for target_obj in clothingItems:
        print(f"Processing {target_obj.name}")
        transfer_vertex_weights(character_obj, target_obj)
        wrap_and_bind_clothing_around_character(character_obj, target_obj)
        parent_clothing_item_to_character(
            target_obj, character_obj, collection_name=f"clothing - {character_obj.name}"
        )
        bake_bodyshape_to_shapekey(character_obj, target_obj)

def parent_clothing_item_to_character(clothing_mesh, character_mesh, collection_name=None):
    # Preconditons
    # 1: We already baked the pose to the clothing mesh
    # Other steps:
    # 1: We

    target_armature = character_mesh.parent
    target_mesh = character_mesh

    if not target_mesh:
        return

    if not target_armature:
        print(
            "Error: Could not find an active Armature deformer modifier on any selected mesh."
        )
        return

    print(f"Found Target Armature: {target_armature.name}")

    # set armature
    set_armature_modifier(clothing_mesh, target_armature)
    non_G8_pose_shapekey = get_shapekey_by_name(clothing_mesh, BAKED_POSE)
    if non_G8_pose_shapekey:
        non_G8_pose_shapekey.value = 1

    if collection_name:
        clothing_collection = ensure_nested_collection(character_mesh, [collection_name])
        add_object_to_collection(clothing_mesh, clothing_collection)

    # Force a refresh across the scene graph viewport and Outliner tree UI
    bpy.context.view_layer.update()
    print("Successfully organized clothing meshes.")
