def serialize_shapekey_driver(shapekey):
    """
    Export the driver configuration of a shapekey's 'value' to JSON.

    :param shapekey: bpy.types.ShapeKey (from mesh.data.shape_keys.key_blocks)
    :param filepath: Path to write the JSON file
    :return: The dict that was written (or None if no driver)
    """
    driver_data = {
        "shapekey_name": shapekey.name,
        "has_driver": False,
    }

    # Look for a driver on the shapekey's value property
    anim_data = shapekey.id_data.animation_data  # id_data is the Key datablock
    if anim_data is None:
        return driver_data

    data_path = f'key_blocks["{shapekey.name}"].value'
    fcurve = anim_data.drivers.find(data_path)

    if fcurve is None:
        return driver_data

    driver = fcurve.driver
    driver_data["has_driver"] = True
    driver_data["data_path"] = data_path
    driver_data["driver_type"] = driver.type
    driver_data["expression"] = driver.expression
    driver_data["use_self"] = driver.use_self
    driver_data["variables"] = []

    for var in driver.variables:
        var_info = {
            "name": var.name,
            "type": var.type,
            "targets": [],
        }
        for tgt in var.targets:
            target_info = {
                "id_type": tgt.id_type,
                "id": tgt.id.name if tgt.id else None,
                "data_path": tgt.data_path,
                "bone_target": tgt.bone_target,
                "transform_type": tgt.transform_type,
                "transform_space": tgt.transform_space,
                "rotation_mode": tgt.rotation_mode,
                "use_local_space": tgt.use_local_space,
            }
            var_info["targets"].append(target_info)
        driver_data["variables"].append(var_info)

    # Driver modifiers (generators, etc.)
    driver_data["modifiers"] = []
    for mod in fcurve.modifiers:
        mod_info = {"type": mod.type}
        if mod.type == 'GENERATOR':
            mod_info.update({
                "coefficients": list(mod.coefficients),
                "poly_order": mod.poly_order,
                "use_additive": mod.use_additive,
            })
        elif mod.type == 'FNGENERATOR':
            mod_info.update({
                "function_type": mod.function_type,
                "amplitude": mod.amplitude,
                "phase_multiplier": mod.phase_multiplier,
                "phase_offset": mod.phase_offset,
                "value_offset": mod.value_offset,
                "use_additive": mod.use_additive,
            })
        driver_data["modifiers"].append(mod_info)
        return driver_data
