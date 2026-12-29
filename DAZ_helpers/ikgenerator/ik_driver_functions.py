

def add_ik_object_visibility_driver(target_obj, armature_obj, invert=False):
    """
    Sets a driver on target_obj's 'Disable in Viewport' (hide_viewport)
    reading 'cwf_use_IK' from armature_obj.data.

    :param target_obj: The object whose viewport visibility will be driven.
    :param armature_obj: The armature object holding the cwf_use_IK property on its data.
    :param invert: If True, hides the object when cwf_use_IK is True (not cwf_use_IK).
    """
    if not target_obj or not armature_obj or armature_obj.type != "ARMATURE":
        raise ValueError("Invalid target_obj or armature_obj provided.")

    # Remove any existing driver on hide_viewport to avoid duplicates
    target_obj.driver_remove("hide_viewport")

    # Add driver to "Disable in Viewport"
    fcurve = target_obj.driver_add("hide_viewport")
    driver = fcurve.driver
    driver.type = "SCRIPTED"

    # Configure the driver variable
    var = driver.variables.new()
    var.name = "use_ik"
    var.type = "SINGLE_PROP"

    target = var.targets[0]
    target.id_type = "ARMATURE"
    target.id = armature_obj.data
    target.data_path = "CWF_use_IK"

    # Set expression (1 = Disabled/Hidden in Viewport, 0 = Enabled/Visible)
    driver.expression = "not use_ik" if not invert else "use_ik"

    return fcurve

