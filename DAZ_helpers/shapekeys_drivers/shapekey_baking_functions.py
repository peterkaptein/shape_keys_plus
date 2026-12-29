import bpy

from ...system.utils.blender_modfier_driver_functions import findModifier
from ...system.utils.blender_refresh_functions import recalculate_meshes
from ...utils.shapekey_flipping import remove_shapekey
from ..models.models_conversion_data import *
from ..shapekeys.shapekey_surfacedeform_functions import (
    bind_surface_deform,
    mute_all_modifiers,
    unbind_surface_deform,
    unmute_modifiers,
)
from ..utils.checks_functions import is_character_armature
from ..utils.context_functions import context_override
from ..utils.selected_object_functions import make_active
from ..utils.shapekey_functions import get_shapekey_by_name
from .object_position_rotation_functions import (
    set_parent_armature_position,  # type: ignore
)
from .shapekey_constants import BAKED_BODYSHAPE_NAME, CLOTHING_FITTER_MODIFIER
from .shapekey_list_functions import mute_all_shapekeys, restore_shapekeys_mutestate, unmute_shape_key


def bake_bodyshape_to_shapekey(
    source_obj,
    target_obj,
    target_shape_name=BAKED_BODYSHAPE_NAME,
    overwrite_existing=True,
):
    if source_obj.data != target_obj.data:
        print(
            "CANCEL bake_bodyshape_to_shapekey: Armatures are not the same for clothing and character."
        )

    # Set pose to zero and mute all deformers
    set_parent_armature_position(source_obj, "REST")
    muted_modifiers = mute_all_modifiers(source_obj)
    muted_target_modifiers = mute_all_modifiers(target_obj)

    # Select target for binding
    make_active(target_obj)

    modifier_name = CLOTHING_FITTER_MODIFIER
    modifier = findModifier(target_obj, modifier_name)

    if not modifier:
        # Not present, not clothing converted
        return

    # Overwrite existing? Then remove old shapekey
    target_keyframes = target_obj.data.shape_keys.key_blocks
    if overwrite_existing and target_shape_name in target_keyframes:
        remove_shapekey(target_keyframes, target_shape_name, target_obj)

    # Mute all shapekeys on target, and unbind surface deform,
    # so we get a pure transfer
    target_mutestate = mute_all_shapekeys(target_obj)
    unbind_surface_deform(target_obj, modifier_name)

    # Make sure we have the baked pose switched on, on target
    unmute_shape_key(target_obj, BAKED_POSE)

    # Force a hard evaluation pass on Blender's dependency graph
    recalculate_meshes()

    # Bind and unute deformation modifier, so it uses the base-shape of the clothing
    bind_surface_deform(target_obj, modifier_name)
    unmute_modifiers([modifier_name])

    # Bake the resulting deformation on the target as a clean shape key
    with context_override(target_obj):
        bpy.ops.object.modifier_apply_as_shapekey(
            keep_modifier=True, modifier=modifier_name
        )

    # Rename the newly baked shape key to match your intended name
    baked_shapekey = target_obj.data.shape_keys.key_blocks[-1]
    baked_shapekey.name = target_shape_name
    # Activate it
    baked_shapekey.value = 1

    # Restore old states
    restore_shapekeys_mutestate(target_obj, target_mutestate)
    unmute_modifiers(muted_modifiers)
    unmute_modifiers(muted_target_modifiers)

    # Show changes in scene
    recalculate_meshes()
    bpy.context.view_layer.update()

    # Done


def bake_pose_to_shapekey(mesh_obj, shape_key_name=BAKED_POSE):
    """
    Bakes the current armature pose and bone scaling deformation of a mesh
    into a functional shape key and sets its influence value to 1.0.

    Parameters:
        mesh_obj (bpy.types.Object): The target mesh object.
        shape_key_name (str): The desired name for the new shape key.

    Returns:
        bpy.types.ShapeKey: The newly created shape key block, or None if failed.
    """

    if is_character_armature(mesh_obj.parent):
        # Already bound to parent
        return

    # 1. Validation checks
    if not mesh_obj or mesh_obj.type != "MESH":
        print("Error: Provided object is not a valid mesh.")
        return None

    # Ensure the mesh has a baseline reference key ("Basis") before creating morphs
    if not mesh_obj.data.shape_keys:
        mesh_obj.shape_key_add(name="Basis")

    old_key = get_shapekey_by_name(mesh_obj, shape_key_name)
    if old_key:
        print(
            f"-> Found existing shape key '{shape_key_name}'. Removing old bake data..."
        )
        mesh_obj.shape_key_remove(old_key)
        bpy.context.view_layer.update()  # Flush deletion through the geometry stack

    # 2. Find the active, visible Armature modifier on the object
    arm_mod = next(
        (
            modifier
            for modifier in mesh_obj.modifiers
            if modifier.type == "ARMATURE" and modifier.show_viewport
        ),
        None,
    )
    if not arm_mod:
        print(f"Error: No active/visible Armature modifier found on '{mesh_obj.name}'.")
        return None

    # 3. Synchronize Blender's context selection to target the mesh
    # Blender operators require the object to be active and selected
    bpy.context.view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)

    # Flush scene matrix evaluations right before baking
    bpy.context.view_layer.update()

    # 4. Bake the deformation stack into a shape key using a robust Context Override
    with context_override(mesh_obj):
        bpy.ops.object.modifier_apply_as_shapekey(
            keep_modifier=True, modifier=arm_mod.name
        )

    # 5. Extract the newly appended key block (always placed at the end of the list)
    new_shape_key = mesh_obj.data.shape_keys.key_blocks[-1]
    new_shape_key.name = shape_key_name

    # Set the influence value directly to 1
    new_shape_key.value = 0

    # 6. Final scene evaluation refresh
    bpy.context.view_layer.update()
    print(
        f"Successfully baked pose to shape key '{shape_key_name}' at 1.0 influence on '{mesh_obj.name}'."
    )
    return new_shape_key


def create_shapekey_from_surface_deform(
    source_obj, target_obj, key_names_list, overwrite_existing
):
    # Called by transfer_shapekeys_via_surface_deform_on_target
    # Here we actually do it

    mod_counts = 0

    modifier_name = CLOTHING_FITTER_MODIFIER
    source_sks = source_obj.data.shape_keys

    # Select target for binding
    make_active(target_obj)

    shape_key_name_list = []
    target_KB = target_obj.data.shape_keys.key_blocks

    print(
        "create_shapekey_from_surface_deform  from ",
        source_obj.name,
        "to",
        target_obj.name,
        key_names_list,
    )

    for sk_name in key_names_list:
        print(sk_name, "exists", sk_name in source_sks.key_blocks)
        if sk_name not in source_sks.key_blocks:
            continue  # Skip. key not in source

        if overwrite_existing and sk_name in target_KB:
            remove_shapekey(target_KB, sk_name, target_obj)

        # TODO:
        # - Remove shapekey and drivers on target if exists
        # - Copy drivers from source
        # - Link drivers to proper parent

        source_shapekey = source_obj.data.shape_keys.key_blocks.get(sk_name)

        if source_shapekey:
            print("found", sk_name)
            # Dial the source shape key to 100% influence
            old_value = source_shapekey.value
            source_shapekey.value = 1.0
            source_shapekey.mute = False

            # Force a hard evaluation pass on Blender's dependency graph
            recalculate_meshes()

            # 4. Bake the resulting deformation on the target as a clean shape key
            with context_override(target_obj):
                bpy.ops.object.modifier_apply_as_shapekey(
                    keep_modifier=True, modifier=modifier_name
                )

            # Rename the newly baked shape key to match your intended name
            baked_shapekey = target_obj.data.shape_keys.key_blocks[-1]
            baked_shapekey.name = sk_name
            baked_shapekey.value = 0

            shape_key_name_list.append(
                {
                    "original_name": sk_name,
                    "copy_name": baked_shapekey.name,
                    "copied_shape_key": baked_shapekey,
                }
            )

            mod_counts += 1
            # Restore the source mesh slider to its original value
            source_shapekey.value = old_value
            source_shapekey.mute = True
            bpy.context.view_layer.update()
        else:
            print("not found", sk_name)

    return shape_key_name_list
