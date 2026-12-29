import bpy

from ...system.utils.blender_modfier_driver_functions import (
    findModifier,
    remove_named_modifier,
)
from ..shapekeys.object_position_rotation_functions import (
    set_parent_armature_position,
)
from ..shapekeys.shapekey_baking_functions import *
from ..shapekeys.shapekey_constants import CLOTHING_FIT_MODIFIER
from ..shapekeys.shapekey_list_functions import *
from ..shapekeys.shapekey_surfacedeform_functions import (
    move_modifier_to_top,
)
from ..utils.checks_functions import is_armature
from ..utils.daz_object_type_identification_functions import (
    is_wearable_object,
)
from .clothing_armature_functions import pose_clothing_armature
from .clothing_conversion_functions import get_conversion_shapekey


def add_triangulate_modifier(source_obj):
    modifier_name="DEFORM_BIND_TRI"
    # 1. Add a temporary Triangulate modifier to the SOURCE object
    # This so we do not get errors on "invalid" quads
    if not findModifier(source_obj,modifier_name):
        tri_mod = source_obj.modifiers.new(name=modifier_name, type='TRIANGULATE')
        tri_mod.quad_method = 'BEAUTY'
        tri_mod.ngon_method = 'BEAUTY'

def wrap_and_bind_clothing_around_character(source_obj, clothing_obj):
    add_triangulate_modifier(source_obj)
    
    set_parent_armature_position(source_obj,"REST")

    if is_armature(clothing_obj):
        if is_wearable_object(obj):
            bpy.data.objects.remove(clothing_obj, do_unlink=True)

            print("remove wearable's armature",clothing_obj.name)
        return
    
    if is_wearable_object(clothing_obj):
        set_parent_armature_position(clothing_obj,"POSE")
    
    pose_clothing_armature(clothing_obj)
    baked=bake_pose_to_shapekey(clothing_obj)
    if baked: baked.value=1
    set_parent_armature_position(clothing_obj,"REST")


    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    original_active = bpy.context.view_layer.objects.active

    # Ensure we have base shape key
    for obj in (source_obj, clothing_obj):
        if not obj.data.shape_keys:
            obj.shape_key_add(name="Basis", from_mix=False)

    original_mute_states=mute_all_shapekeys(source_obj)
    
    
    # Use shapekey as basis for surface deform, to fit clothing to our mesh
    # This is how DAZ does it as well
    shape_key_name=get_conversion_shapekey(clothing_obj)
    conversion_skapekey=unmute_shape_key(source_obj, shape_key_name)
    
    if conversion_skapekey: conversion_skapekey.value=1

    add_outside_shrinkwrap(source_obj, clothing_obj)
    add_surfaceDeform(source_obj,clothing_obj)

    # Add all shapekeys by activating them and use deform to set them as shapekeys
    # Process only the filtered subset names
    # convertSurfaceDeformIntoSK(source_obj,target_obj,key_names_list)

    # 5. CONVERSION CLEANUP:    
    # set conv SK to zero
    if conversion_skapekey: conversion_skapekey.value=0                 
    # Revert every shape key back to its initial user settings
    restore_shapekeys_mutestate(source_obj,original_mute_states)

    set_parent_armature_position(source_obj,"POSE")
    set_parent_armature_position(clothing_obj,"POSE")
    make_active(original_active)
    

# ======================================================================
# CONVERSION AND SHAPE KEYS


                
def add_surfaceDeform(body_obj,deform_obj):
    modifier_name=CLOTHING_FIT_MODIFIER
    
    # Always create fresh when binding
    remove_named_modifier(deform_obj, modifier_name)
    
 
    # FORCE Blender to calculate the Surface Deform movement
    recalculate_meshes()
    
    # 2. Add Surface Deform Modifier to Target (the reliable topology-independent method)
    sd_mod = deform_obj.modifiers.new(name=modifier_name, type='SURFACE_DEFORM')
    sd_mod.target = body_obj
    
    # Select target for binding
    deform_obj.select_set(True)
    bpy.context.view_layer.objects.active = deform_obj

    move_modifier_to_top(deform_obj, sd_mod.name)
    # Bind deform
    bpy.ops.object.surfacedeform_bind(modifier=sd_mod.name)

    # done
    

def add_outside_shrinkwrap(body_obj,wrap_obj):
    
    modifier_name="SHRINKWRAP_OUTSIDE"
    
    # Always create fresh when binding
    remove_named_modifier(wrap_obj, modifier_name)

    # 1. Add the Shrinkwrap modifier
    sw_mod = wrap_obj.modifiers.new(name=modifier_name, type='SHRINKWRAP')
    
    # 2. Assign the target mesh
    sw_mod.target = body_obj
    
    # 3. Set the mode to Target Normal Project
    sw_mod.wrap_method = 'TARGET_PROJECT'
    
    # 4. Set the snap mode to Outside
    sw_mod.wrap_mode = 'OUTSIDE'
    
    sw_mod.offset = 0.005
    
    move_modifier_to_top(wrap_obj, modifier_name) 
    
    print(f"Successfully added outside Target Normal Project Shrinkwrap to {wrap_obj.name}")
