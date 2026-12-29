import bpy  # type: ignore

from ..utils.daz_object_type_identification_functions import (
    target_is_armature,
    target_is_mesh,
)


def copy_all_missing_object_properties_and_drivers(source_obj, target_obj):
    """
    Copy all custom properties from source armature to target armature,
    and copy the drivers on those properties.
    """
    
    if not source_obj or not target_obj:
        print("Not able to copy properties and drivers. No target or source object selected.")
        return
    
    print(f"Copy all properties and drivers from: '{source_obj.name}' to: '{target_obj.name}'")

    # 1. Copy all custom properties
    copy_all_missing_object_properties(source_obj,target_obj)

    # 2. Copy all drivers on these properties
    copy_all_object_property_drivers(source_obj, target_obj, replace_existing_driver=False)


##########################################3
# HELPER FUNCTIONS

def copy_all_missing_object_properties(source_obj,target_obj):
    for prop_name in source_obj:
        if prop_name.startswith("_"):  # Skip internal properties like _RNA_UI
            continue
            
        # Avoid overwriting existing properties on target (copy only if absent)
        if prop_name in target_obj:
            print(f"Property '{prop_name}' already exists on target, skipping.")
            continue
            
        # Directly assign value; if it's an ID reference and you need a copy, handle separately
        try:

            # ... inside your copy function ...
            value = source_obj[prop_name]

            # Check if the value is a Blender ID data-block (Driver, etc.)
            if value and value.type and value.type in ["MESH","ARMATURE"]:
                return False 

            if isinstance(value, bpy.types.ID):
                # Copy the ID data-block itself, then assign the *new* copy
                # Note: .copy() may not be supported for all ID types, but works for Objects/Meshes/etc.
                new_value = value.copy()
                target_obj[prop_name] = new_value
                print(f"Copied property '{prop_name}' with a new ID copy: {new_value.name}")
            else:
                # For basic types (int, float, string, bool), direct assignment is safe
                target_obj[prop_name] = value
                print(f"Copied basic property '{prop_name}'")

            print(f"Copied custom property: '{prop_name}'")
            return True
        except Exception as e:
            print(f"Failed to copy property '{prop_name}': {e}")
            return False


def copy_all_object_property_drivers(source_obj, target_obj, replace_existing_driver=False):

    # Drivers are stored in source_arm.animation_data.drivers
    if not source_obj.animation_data or not source_obj.animation_data.drivers:
        print("Source armature has no drivers.")
        return

    # Ensure target has animation_data
    if not target_obj.animation_data:
        target_obj.animation_data_create()

    for src_driver in source_obj.animation_data.drivers:
        # Ensure target has animation data
        if not target_obj.animation_data:
            target_obj.animation_data_create()
        
        tgt_drivers = target_obj.animation_data.drivers
        
        # 1. Try to find an existing driver at the same data path and index
        data_path = src_driver.data_path
        array_index = src_driver.array_index
        
        # find() returns the FCurve if it exists, otherwise None
        existing_fcurve = tgt_drivers.find(data_path, index=array_index)
        
        # 2. If it exists, remove it
        if existing_fcurve:
            if replace_existing_driver:
                tgt_drivers.remove(existing_fcurve)
            else:
                # Exit
                return
        
        # 3. Now it is safe to copy the new driver from the source
        new_driver = tgt_drivers.from_existing(src_driver=src_driver)
        bind_driver_variables_to_target_object(new_driver, target_obj)

        print(f"Copied driver: '{src_driver.data_path}' to armature: '{target_obj.name}'")



def copy_and_bind_shapekey_driver(source_obj, target_obj, source_sk_name,copied_sk_name):
    """
    Copy the driver(s) connected to a specific shape key from source mesh to target mesh.
    
    :param source_obj: Source mesh object
    :param target_obj: Target mesh object
    :param shapekey_name: Name of the shape key whose driver(s) to copy
    """
    src_keys = source_obj.data.shape_keys
    tgt_keys = target_obj.data.shape_keys
    
    if not src_keys or not src_keys.animation_data:
        print("Source has no shape key drivers.")
        return
    if not tgt_keys:
        print("Target has no shape keys.")
        return
    
    # Check that the shape key exists on both meshes
    if source_sk_name not in src_keys.key_blocks:
        print(f"Shape key '{source_sk_name}' not found on source.")
        return
    if copied_sk_name not in tgt_keys.key_blocks:
        print(f"Shape key '{copied_sk_name}' not found on target.")
        return
    
    # Ensure target has animation_data
    if not tgt_keys.animation_data:
        tgt_keys.animation_data_create()
    
    tgt_drivers = tgt_keys.animation_data.drivers
    
    # Build the expected data path prefix for this shape key
    source_prefix = f'key_blocks["{source_sk_name}"]'
    target_prefix = f'key_blocks["{copied_sk_name}"]'

    copied_count = 0
    
    for sk_driver in src_keys.animation_data.drivers:
        data_path = sk_driver.data_path
        
        # Only process drivers whose data_path references the specified shape key
        if not data_path.startswith(source_prefix):
            continue

        tgt_data_path=data_path.replace(source_prefix, target_prefix)
        
        # Remove any existing driver at the same path on target to avoid duplicates
        existing = tgt_drivers.find(tgt_data_path, index=sk_driver.array_index)
        if existing:
            tgt_drivers.remove(existing)
        
        # Copy the driver
        try:
            driver=tgt_drivers.from_existing(src_driver=sk_driver)
            driver.data_path=tgt_data_path

            bind_driver_variables_to_target_object(driver, target_obj)

        except Exception as e:
            print(f"Failed to copy driver for '{source_sk_name}': {e}")
            continue
        
        copied_count += 1
        print(f"Copied driver for shape key: {source_sk_name} (path: {data_path})")
    
    if copied_count == 0:
        print(f"No drivers found for shape key '{source_sk_name}'.")
    else:
        print(f"Done. Copied {copied_count} driver(s) for '{source_sk_name}'.")


def bind_driver_variables_to_target_object(driver, target_obj):
    """
    Re-points all variables of an existing driver to a given armature object.

    :param fcurve: The driver FCurve (e.g., from shape_keys.animation_data.drivers).
    :param armature_obj: The armature Object to connect the variables to.
    :return: Number of variables updated.
    """
    if not driver or not driver.driver:
        print("No valid driver FCurve provided.")
        return 0

    driver = driver.driver
    updated = 0

    for var in driver.variables:
        # Only TRANSFORMS and SINGLE_PROP variables have meaningful targets
        if var.type not in {'TRANSFORMS', 'SINGLE_PROP'}:
            continue

        for target in var.targets:
            # Point the variable's ID to the armature object
            if target_is_armature(target.id) and target_obj.parent:
                target.id = target_obj.parent

            if target_is_mesh(target.id):
                target.id = target_obj

            # If the variable is a transform on a bone, ensure it uses a bone target
            if var.type == 'TRANSFORMS':
                # Keep the existing bone_target if set; otherwise, it's on the object itself
                # (bone_target may be empty if the driver reads object-level transforms)
                pass

            # For SINGLE_PROP, the data_path may point to pose.bones["..."].<prop>
            # It will now resolve against the new armature.
            updated += 1

    # Force a dependency graph update so the driver re-evaluates
    target_obj.update_tag()
    if target_obj.parent:
        target_obj.parent.update_tag()
        
    bpy.context.view_layer.update()

    return updated
