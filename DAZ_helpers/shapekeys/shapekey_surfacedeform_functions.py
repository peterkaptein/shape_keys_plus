import bpy

from ...system.utils.blender_modfier_driver_functions import *
from ...system.utils.blender_refresh_functions import *
from ..utils.context_functions import context_override
from ..utils.selected_object_functions import *
from .shapekey_constants import CLOTHING_FIT_MODIFIER


def add_triangulate_to_surfaceDeform_source(source_obj):
    modifier_name="DEFORM_BIND_TRI"
    # 1. Add a temporary Triangulate modifier to the SOURCE object
    # This so we do not get errors on "invalid" quads
    if not findModifier(source_obj,modifier_name):
        tri_mod = source_obj.modifiers.new(name=modifier_name, type='TRIANGULATE')
        tri_mod.quad_method = 'BEAUTY'
        tri_mod.ngon_method = 'BEAUTY'

    print("add_triangulate_to_surfaceDeform_source  to ",source_obj.name)




def move_modifier_to_top(obj, modifier_name):
    # 1. Verify the modifier exists on the object
    if modifier_name not in obj.modifiers:
        print(f"Error: Modifier '{modifier_name}' not found on {obj.name}.")
        return False
        
    # 2. Set the object as active (required for context-sensitive modifier operators)
    bpy.context.view_layer.objects.active = obj
    
    # 3. Move the modifier to index 0 (the top of the stack)
    # Using a temporary context override protects against window focus issues

    
    with context_override(obj):
        bpy.ops.object.modifier_move_to_index(modifier=modifier_name, index=1)
        
    print(f"Successfully moved '{modifier_name}' to the top of the stack on {obj.name}.")
    return True


def mute_all_modifiers(obj=None, record=True, skiplist=["DEFORM_BIND_TRI"]):  # noqa: B006


    muted = []

    for mod in obj.modifiers:
        if not mod.show_viewport:      # already muted -> skip
            continue
        if mod.name in skiplist or mod.type == 'SUBSURF':
            continue

        mod.show_viewport = False
        mod.show_render = False        # optional: also mute in renders
        if record:
            muted.append((obj, mod))

    recalculate_meshes()
    return muted


def bind_surface_deform(target_obj, modifier_name=None):

    # Ensure target is a mesh
    if target_obj.type != 'MESH':
        raise TypeError(f"Target '{target_obj.name}' must be a MESH object")

    # Find the Surface Deform modifier
    mod = target_obj.modifiers.get(modifier_name)

    if not mod:
        return
    
    if mod.type != 'SURFACE_DEFORM':
        print(f"Modifier '{modifier_name}' is not a SURFACE_DEFORM modifier")
        return None
    
    if mod.is_bound:
        # Already bound
        return mod

    # Bind: requires the object to be active and in Object Mode
    bpy.context.view_layer.objects.active = target_obj
    if target_obj.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    bpy.ops.object.surfacedeform_bind(modifier=mod.name)

    return mod


def unbind_surface_deform(obj, modifier_name=None):
    mod = None
    
    mod = obj.modifiers.get(modifier_name)

    if mod is None:
        return mod

    if mod.type != 'SURFACE_DEFORM':
        print(f"Modifier '{modifier_name}' is not a SURFACE_DEFORM modifier")
        return None


    try:
        if mod.is_bound:
            bpy.context.view_layer.objects.active = obj
            if obj.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')

            # Toggle the binding
            bpy.ops.object.surfacedeform_bind(modifier=mod.name)
    except RuntimeError:
        # Not bound — nothing to unbind
        pass

    return mod

def unmute_modifiers(muted_list):
  
    for obj, mod in muted_list:
        if isinstance(mod, str):
            mod=obj.modifiers.get(mod)

        if mod.type == 'SUBSURF':
            # Skip
            continue

        mod.show_viewport = True
        mod.show_render = True

def unmute_modifier(obj,modifier_name):

    mod = findModifier(obj,modifier_name)
    if not mod:
        return

    mod.show_viewport = True
    mod.show_render = True

    return mod

def add_surfaceDeform_to_target(body_obj,deform_obj, modifier_name=CLOTHING_FIT_MODIFIER):
    
    # Always create fresh when binding
    remove_named_modifier(deform_obj, modifier_name)
    print("add_surfaceDeform_to_target  from ",deform_obj.name, "to",body_obj.name)
 
    
    
    # 2. Add Surface Deform Modifier to Target (the reliable topology-independent method)
    sd_mod = deform_obj.modifiers.new(name=modifier_name, type='SURFACE_DEFORM')
    sd_mod.target = body_obj
    recalculate_meshes()

    move_modifier_to_top(deform_obj, sd_mod.name)

    # Some versions of Blender require entering object mode and ensuring the object is active
    bpy.ops.object.mode_set(mode='OBJECT')
    make_active(deform_obj)
    recalculate_meshes()

    print("============= bind SD")

    with bpy.context.temp_override(object=deform_obj, active_object=deform_obj):
        bpy.ops.object.surfacedeform_bind(modifier=sd_mod.name)

    if sd_mod.is_bound:
        print("SD HAS BEEN BOUND")
    else:
        print("SD HAS NOT BEEN BOUND")

    return modifier_name

    # done

