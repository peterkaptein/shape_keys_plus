
import os

from .checks_functions import is_armature
from .data_load_save_functions import ensure_directory
from .daz_object_type_identification_functions import get_daz_type, is_wearable_object
from .selected_object_functions import get_selected_mesh


def get_user_home_folder():
    # Get user home directory
    return os.path.expanduser("~")


def get_user_documents_folder():
    # Determine Documents path based on operating system
    documents = os.path.join(get_user_home_folder(), "Documents")

    return documents


def get_user_CWF_blender_folder():
    # Get user home directory
    full_path = os.path.join(
        get_user_documents_folder(), "blender", "CharacterWorkflow"
    )

    # ensure it exists
    if not os.path.exists(full_path):
        os.makedirs(full_path)

    return full_path


def get_selected_object_context_dir():

    root_path = get_user_CWF_blender_folder()
    selected_mesh = get_selected_mesh()

    if is_armature(selected_mesh):
        raise ValueError(f"Selected object '{selected_mesh.name}' is an  armature.")

    return_dir = ""
    # Ensure trailing separator so Blender opens INSIDE the folder rather than selecting it
    if root_path and selected_mesh:
        object_type = is_wearable_object(selected_mesh) or ""
        daz_type = get_daz_type(selected_mesh)
        if object_type:  # clothin, etc
            return_dir = os.path.join(root_path, daz_type, object_type, "")

        if daz_type:  # Genesis 8, animal, etc
            return_dir = os.path.join(root_path, daz_type, "other", "")

        if not return_dir:
            return_dir = os.path.join(root_path, "blender_mesh", "")

        ensure_directory(return_dir)
        return return_dir

    return None



    