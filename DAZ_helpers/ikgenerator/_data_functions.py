from ..utils.selected_object_functions import get_armature
from .classes_ik_definition_workers import ik_definition_handler

armature_ik_setup = ik_definition_handler()
previously_selected_armature = None


def get_ik_definitions_from_armature():
    global armature_ik_setup
    global previously_selected_armature
    armature = get_armature()

    if previously_selected_armature == armature:
        # already done
        return armature_ik_setup

    previously_selected_armature = armature

    if not "armature_bone_settings_json" in armature:
        armature_ik_setup = ik_definition_handler()
        return armature_ik_setup

    # recover saved settings
    json_string = armature["armature_bone_settings_json"]

    armature_ik_setup.inject_from_json(json_string)
    return armature_ik_setup

def reset_ik_definitions():
    global armature_ik_setup
    armature_ik_setup = ik_definition_handler()
    armature_ik_setup.store_ik_definitions_on_armature()

