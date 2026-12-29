import os

from ...DAZ_bridge.DAZ_diffemorphic import load_daz_morphs
from ...system.importexport.json_file_functions import import_json_shapekey_data
from ...system.utils.blender_environment_functions import (
    show_default_cursor,
    show_spinning_cursor,
)
from ..ikgenerator._data_functions import get_ik_definitions_from_armature
from ..posing.pose_import_export_functions import import_pose_from_json
from ..utils.selected_object_functions import (
    get_selected_mesh,
    make_active,
)
from ..utils.user_file_context_functions import get_user_CWF_blender_folder


def save_json_to_CWF_blender_folder(json_string: str, sub_folder: str, file_name: str):

    # Get user home directory
    full_path = os.path.join(get_user_CWF_blender_folder(), sub_folder, file_name)

    # ensure folder exists
    if not os.path.exists(os.path.dirname(full_path)):
        os.makedirs(os.path.dirname(full_path))

    # save json-file
    with open(full_path, "w") as f:
        f.write(json_string)

    return full_path

def get_filtered_files(directory, valid_ext)->list[str]:

    show_spinning_cursor()  
    
    all_file_names = sorted(
        [
            f
            for f in os.listdir(directory)
            if os.path.splitext(f)[1].lower() in valid_ext
        ],
        key=str.lower,
    )

    show_default_cursor()

    # Group files by "base name" (strip the ".something" part before the extension)
    groups = {}
    for filename in all_file_names:
        stem, ext = os.path.splitext(filename)  # e.g. ("foo.bar", ".png")
        # The base is the first dot-separated segment of the stem.
        # "foo"          -> "foo"
        # "foo.bar"      -> "foo"
        # "foo.bar.baz"  -> "foo"
        base = stem.split(".", 1)[0]
        groups.setdefault(base, []).append(filename)


    show_spinning_cursor()
    # For each group, keep the largest file by size on disk
    kept = []
    for base, filenames in groups.items():
        if len(filenames) == 1:
            kept.append(filenames[0])
            continue

        # Pick the largest by file size; tie-break by name for determinism
        def file_size(fn):
            try:
                return os.path.getsize(os.path.join(directory, fn))
            except OSError:
                return -1

        largest = max(filenames, key=lambda fn: (file_size(fn), fn))
        kept.append(largest)
    
    show_default_cursor()

    return sorted(kept, key=str.lower)



def load_cws_user_file(full_path, file_type=None):
    fp_lc = full_path.lower()
    # We enforce the folder structure, so we can detect what type of file it is.
    if "ik_setup" in fp_lc:
        settings = get_ik_definitions_from_armature()
        settings.load_structure(full_path)
        settings.ensure_ik_setup()
        settings.store_ik_definitions_on_armature()

    if "shape_key" in fp_lc:
        # Load shape key
        make_active(get_selected_mesh())
        import_json_shapekey_data(get_selected_mesh(), full_path)

    # Poses
    if "pose" in fp_lc:
        # Load pose
        import_pose_from_json(get_selected_mesh(), full_path)

    if file_type=="morph":
        load_daz_morphs(None, full_path, shapekey_value=1)


