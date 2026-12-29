# Blender 4.2+ (Extensions system)
import json
import os
from pathlib import *
from urllib.parse import *

from bl_ext.user_default.import_daz import *  # type: ignore
from bpy.props import CollectionProperty, StringProperty  # type: ignore
from bpy.types import Operator  # type: ignore
from bpy_extras.io_utils import ImportHelper

from ..DAZ_helpers.utils.checks_functions import is_mesh
from ..DAZ_helpers.utils.data_load_save_functions import load_duf_dsf_json
from ..DAZ_helpers.utils.daz_object_type_identification_functions import get_daz_folder
from ..DAZ_helpers.utils.selected_object_functions import get_armature, getGenesisMesh
from ..DAZ_helpers.utils.shapekey_functions import ensure_shapekeys
from ..system.utils.blender_object_select_deselect_functions import (
    deselect_all_objects,
    select_objects,
)
from ..system.utils.defer_actions import defer_action  # type: ignore
from ..utils.class_registration_functions import register_class, unregister_class
from .DAZ_diff_classes import *


# Helper to import Diffeomorphic cleanly across Blender 4.1 and 4.2+
def get_daz_api():
    try:
        from bl_ext.user_default.import_daz import api, settings  # type: ignore

        return api, settings
    except ImportError:
        from import_daz import api, settings  # type: ignore

        return api, settings


_daz_locations_cache = []


def get_DAZ_global_settings() -> GlobalSettings:
    api, settings = get_daz_api()
    return settings.GS


GENESIS_VERSION_TYPE = [
    # --- Genesis 9 (Unified Base Figure) ---
    (   ".",
        "Select",
        "Select",
    ),
    (
        "/",
        "All / root dir",
        "Unified Genesis 9 base figure (shared base for masculine and feminine shapes)",
    ),
    (
        "Animals/",
        "Animals",
        "Unified Genesis 9 base figure (shared base for masculine and feminine shapes)",
    ),
    (
        "Creatures/",
        "Creatures",
        "Unified Genesis 9 base figure (shared base for masculine and feminine shapes)",
    ),
    (
        "Environments/",
        "Environments",
        "Unified Genesis 9 base figure (shared base for masculine and feminine shapes)",
    ),
    (
        "Props/",
        "Props",
        "Unified Genesis 9 base figure (shared base for masculine and feminine shapes)",
    ),
    (
        "People/Genesis 9/",
        "Genesis 9",
        "Unified Genesis 9 base figure (shared base for masculine and feminine shapes)",
    ),
    # --- Genesis 8 / 8.1 ---
    (
        "People/Genesis 8 Female/",
        "Genesis 8 Female",
        "Genesis 8 and 8.1 Female base figures, clothing, poses, and morphs",
    ),
    (
        "People/Genesis 8 Male/",
        "Genesis 8 Male",
        "Genesis 8 and 8.1 Male base figures, clothing, poses, and morphs",
    ),
    # --- Genesis 3 ---
    (
        "People/Genesis 3 Female/",
        "Genesis 3 Female",
        "Genesis 3 Female base figures, clothing, poses, and morphs",
    ),
    (
        "People/Genesis 3 Male/",
        "Genesis 3 Male",
        "Genesis 3 Male base figures, clothing, poses, and morphs",
    ),
]
GENESIS_ITEM_TYPES = [
    # --- Genesis 9 (Unified Base Figure) ---
    (
        "Clothing",
        "Clothing",
        "",
    ),
    # --- Genesis 8 / 8.1 ---
    (
        "Poses",
        "Poses",
        "Genesis 8 and 8.1 Female base figures, clothing, poses, and morphs",
    ),
    # --- Genesis 8 / 8.1 ---
    (
        "Hair",
        "Hair",
        "Genesis 8 and 8.1 Female base figures, clothing, poses, and morphs",
    ),
    (
        "Accessories",
        "Accessories",
        "Genesis 8 and 8.1 Female base figures, clothing, poses, and morphs",
    ),
    (
        "Anatomy",
        "Anatomy",
        "Genesis 8 and 8.1 Female base figures, clothing, poses, and morphs",
    ),
    (
        "Props",
        "Props",
        "Genesis 8 and 8.1 Male base figures, clothing, poses, and morphs",
    ),
    # --- Genesis 3 ---
    (
        "Characters",
        "Characters",
        "Genesis 3 Female base figures, clothing, poses, and morphs",
    ),
]


# Record all objects in the scene before import
_objects_before = []


def daz_import_record_objects_before_import():
    global _objects_before
    _objects_before = set(bpy.data.objects)


def daz_import_get_new_objects(select=False):

    # Take the difference after import to get all newly added objects
    objects_after = set(bpy.data.objects)
    objects_before = set(_objects_before)
    imported_objects = objects_after - objects_before

    imported_objects.add(getGenesisMesh())

    result = list(imported_objects)

    if select:
        deselect_all_objects()
        select_objects(result)

    return result


def get_daz_locations_callback(self, context):
    global _daz_locations_cache
    _daz_locations_cache = []  # Reset cache with default option
    _daz_locations_cache.append((".","Select","Select"))
    daz_global_settings = get_DAZ_global_settings()

    try:
        dirs = daz_global_settings.contentDirs
        if not dirs:
            return [("NONE", "No Daz dirs", "Place pose files next to this .blend")]

        # Build the enum tuples: (Identifier, UI Label, Tooltip/Description)
        for dir in dirs:
            _daz_locations_cache.append((dir, Path(dir).name, dir))

    except Exception as e:
        return [("ERROR", f"Error reading files: {str(e)}", "")]

    return _daz_locations_cache


class DAZ_OT_LoadClothingBrowser(Operator, ImportHelper):
    """Open file dialog in the default clothing folder and load selected items"""

    bl_idname = "daz_custom.load_clothing_browser"
    bl_label = "Load DAZ Clothing"
    bl_options = {"REGISTER", "UNDO"}  # noqa: RUF012

    default_dir = ""  # Set this via panel

    # Filter file dialog to .duf files (and show thumbnails in Blender's file browser)
    filename_ext = ".duf"
    filter_glob: StringProperty(default="*.duf", options={"HIDDEN"})  # type: ignore

    # Required properties for multi-file selection in Blender's file browser
    directory: StringProperty(subtype="DIR_PATH") # type: ignore
    files: CollectionProperty(
        type=bpy.types.OperatorFileListElement, options={"HIDDEN", "SKIP_SAVE"}
    )  # type: ignore

    def invoke(self, context, event):
        # 1. Determine your default starting folder
        # You can pull this from your AddonPreferences or Diffeomorphic's GS.dazPaths
        daz_import_record_objects_before_import()

        scene = context.scene

        default_dir = scene.daz_locations
        # Ensure trailing separator so Blender opens INSIDE the folder rather than selecting it
        if default_dir:
            self.filepath = os.path.join(
                default_dir, scene.daz_characters, scene.daz_filetype, ""
            )
            self.directory = os.path.join(
                default_dir, scene.daz_characters, scene.daz_filetype, ""
            )

        print("LOAD FROM:", self.filepath)

        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        load_DAZ_assets(
            self,
            context,
            directory=self.directory,
            files=self.files,
            filepath=self.filepath,
        )


def load_DAZ_assets(self, context, filepath=None, directory=None, files=None):
    api, _ = get_daz_api()
    daz_import_record_objects_before_import()

    print("DAZ bridge - load_DAZ_assets")

    selected_paths = None
    # Build full filepaths from the selected items
    if directory and files:
        selected_paths = [os.path.join(directory, f.name) for f in files if f.name]

    # Fallback if a single path was entered directly into filepath
    if not selected_paths and filepath and os.path.isfile(filepath):
        selected_paths = [filepath]

    if not selected_paths:
        self.report({"WARNING"}, "No .duf asset files selected.")
        return {"CANCELLED"}

    # Enable silent mode so Diffeomorphic doesn't interrupt batch imports with popups
    api.set_silent_mode(True)
    try:
        print(dir(bpy.ops.daz))
        # Option A: Standard DAZ Importer (imports raw clothing meshes/rigs)
        # Uses Diffeomorphic's multi-file selection helper
        api.set_selection(selected_paths)
        bpy.ops.daz.import_daz_manually(
            fitMeshes="MORPHED",  # Use 'UNMORPHED' for un-fitted library .duf presets
            materialMethod="EXTENDED_PRINCIPLED",
        )

        # Option B: Alternatively, use Easy Import DAZ (auto-merges rigs & transfers morphs)
        # bpy.ops.daz.easy_import_daz(
        #     directory=self.directory,
        #     files=[{"name": os.path.basename(p)} for p in selected_paths],
        #     useTransferClothes=True,
        #     useJcms=True,
        # )
    finally:
        api.set_silent_mode(False)

    new_objects = daz_import_get_new_objects(select=True)
    activate_mesh(new_objects)

    # Debugging
    save_daz_data_as_json()

    # Loads DUF JSON and retrieves morph files.
    # Automatically translates "".bla.png" image references to ".duf".
    load_DUF_character_and_JCM_morphs(context, filepath)
    load_default_jcms()
    self.report({"INFO"}, f"Imported {len(selected_paths)} DAZ clothing item(s).")
    return {"FINISHED"}


def activate_mesh(new_objects):
    # fins mesh, set as active object
    deselect_all_objects()
    for obj in new_objects:
        if is_mesh(obj):
            select_objects([obj])
            bpy.context.view_layer.objects.active = obj
            return


class DAZ_OT_LoadPose(bpy.types.Operator):
    """Open a file browser to select and load a DAZ pose (.duf)"""

    bl_idname = "daz.load_pose"
    bl_label = "Load DAZ Pose"
    bl_options = {"REGISTER", "UNDO"}

    # This property holds the filepath chosen in the browser
    filepath: bpy.props.StringProperty(subtype="FILE_PATH")  # type: ignore

    # Restrict the browser to show only .duf files
    filter_glob: bpy.props.StringProperty(default="*.duf", options={"HIDDEN"})  # type: ignore

    def invoke(self, context, event):
        # This opens the file selector and pauses the script
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        load_daz_pose(self.filepath)


def load_daz_pose(self, full_path):
    # 1. Check if an armature is selected
    print("DAZ bridge - load_daz_pose")
    armature = get_armature()
    if not armature or armature.type != "ARMATURE":
        self.report({"ERROR"}, "Please select an armature first")
        return {"CANCELLED"}

    # 2. Check if the Diffeomorphic add-on is available
    if not hasattr(bpy.ops.daz, "import_pose"):
        self.report({"ERROR"}, "Diffeomorphic DAZ Importer add-on not found")
        return {"CANCELLED"}

    full_path_lc = full_path.lower()
    useConvert = False

    if "genesis 9" in full_path_lc:
        useConvert = (True,)  # Enable pose conversion
        srcCharacter = ("genesis_9",)
    if "genesis 3" in full_path_lc:
        useConvert = (True,)  # Enable pose conversion
        srcCharacter = ("genesis_3",)

    # 3. Pass the selected file to the Diffeomorphic importer
    try:
        # get_absolute_paths expects a list of paths
        directory = os.path.dirname(full_path)
        filename = os.path.basename(full_path)

        if not useConvert:
            result = bpy.ops.daz.import_pose(
                directory=directory, files=[{"name": filename}]
            )
        else:
            result = bpy.ops.daz.import_pose(
                directory=directory,
                files=[{"name": filename}],
                useConvert=True,  # Enable pose conversion
                srcCharacter=srcCharacter,
            )

        self.report({"INFO"}, f"Pose loaded from: {full_path}")
        return {"FINISHED"}
    except Exception as e:  # noqa: BLE001
        self.report({"ERROR"}, f"Failed to import pose: {e}")
        print(e)
        return {"CANCELLED"}


def load_daz_materials(self, filepath):
    print("DAZ bridge - load_daz_materials")
    # Ensure you have an active mesh object selected
    active_obj = bpy.context.active_object
    if active_obj and active_obj.type == "MESH":
        self.report({"INFO"}, "Loading DAZ material")
        # This operator typically requires the filepath to the .duf material file
        # You may need to check the exact parameters for your version, but the core usage is:
        bpy.ops.daz.import_daz_materials(filepath=filepath)

        return

    self.report({"ERROR"}, "Failed Loading DAZ material")


def load_daz_morphs(self, full_path, shapekey_value=0):

    print("Daz Bridge - Load morph:", full_path)

    directory = os.path.dirname(full_path)  # "/home/user/projects"
    filename = os.path.basename(full_path)

    # Ensure the correct mesh is active
    mesh_obj = bpy.context.active_object

    if mesh_obj and mesh_obj.type == "MESH":
        ensure_shapekeys(mesh_obj)
        bpy.ops.daz.import_custom_morphs(
            directory=directory,
            files=[{"name": filename}],
            onDrivers="NONE",
        )
        key_blocks = mesh_obj.data.shape_keys.key_blocks
        last_shapekey = key_blocks[-1]
        last_shapekey.value = shapekey_value


def load_character_JCM_morphs(self, full_path):
    # Ensure the correct mesh is active
    mesh_obj = bpy.context.active_object
    ensure_shapekeys(mesh_obj)

    LOADED_JCMS = "loaded_JCMS"
    if LOADED_JCMS not in mesh_obj:
        mesh_obj[LOADED_JCMS] = []

    print("Daz Bridge - Load morph:", full_path)

    directory = os.path.dirname(full_path)  # "/home/user/projects"

    loaded_jcms = list(mesh_obj[LOADED_JCMS] or [])

    if directory in loaded_jcms:
        # already done
        return

    mesh_obj[LOADED_JCMS] = loaded_jcms.append(directory)

    print("DAZ bridge - load_daz_JCM_morphs")
    filenames = get_jcm_files(directory)
    print(filenames)

    files = [{"name": file} for file in filenames]

    # Do specific drivers first
    if mesh_obj and mesh_obj.type == "MESH":
        bpy.ops.daz.import_custom_morphs(
            directory=directory,
            files=files,
            onDrivers="RIG",
        )


def get_jcm_files(directory):
    """Returns a list of filenames containing 'jcm' (case-insensitive)."""
    if not os.path.isdir(directory):
        return []

    # os.scandir is the fastest way to iterate a directory
    with os.scandir(directory) as entries:
        return [
            entry.name
            for entry in entries
            if entry.is_file() and "jcm" in entry.name.lower()
        ]


def load_default_jcms():
    """
    Loads default JCMs onto the specified mesh or armature.
    """
    mesh_obj = bpy.context.active_object
    ensure_shapekeys(mesh_obj)

    LOADED_JCMS = "loaded_JCMS"
    if LOADED_JCMS not in mesh_obj:
        mesh_obj[LOADED_JCMS] = []

    loaded_jcms = list(mesh_obj[LOADED_JCMS] or [])
    if "load_default_jcms" in loaded_jcms:
        return

    loaded_jcms.append("load_default_jcms")
    mesh_obj[LOADED_JCMS] = loaded_jcms

    # 3. Call the JCM importer
    # This imports the selected joint corrective morphs (standard base figure JCMs)
    try:
        bpy.ops.daz.import_jcms()
        print("Successfully initiated JCM import.")
    except RuntimeError as e:
        print(f"Operator failed: {e}")
        print("Ensure the active object is the character's mesh or armature.")


def set_object_active_by_id(context, id):
    selected = context.selected_objects
    for obj in selected:
        obj_id = obj.name.split(".")[0]
        if obj_id == id:
            context.view_layer.objects.active = obj


def load_DUF_character_and_JCM_morphs(context, duf_filepath):

    morph_list = get_morph_list_from_DAZ_duf_file(duf_filepath)

    daz_root = context.scene.daz_folder_enums.daz_locations

    print(dict_to_console_string(morph_list))

    print(f"Loading morph urls from '{daz_root}'")

    morph_paths = []
    for item in morph_list:
        url = item["url"].split("#")[0]
        parent_id = item["parent"]
        set_object_active_by_id(context, parent_id)

        # Get relative location and full path
        relative_location = unquote(url)
        full_path = daz_root + relative_location

        # Split for DAZ loader
        directory = os.path.dirname(full_path)
        morph_paths.append(directory)

        # load morphs, set to 1, so they are activated
        load_daz_morphs(None, full_path, shapekey_value=1)

        load_character_JCM_morphs(None, full_path)

    # Store paths, so we can select other morphs from this character more easily
    active_object = bpy.context.active_object
    active_object["morph_paths"] = morph_paths


def dict_to_console_string(data, indent=2):
    """
    Converts a (potentially nested) dictionary into a formatted string
    suitable for printing to the Blender console.

    :param data: The dictionary to convert
    :param indent: Number of spaces for indentation
    :return: A formatted string
    """

    def sanitize(value):
        # Handle basic types
        if isinstance(value, (int, float, str, bool)) or value is None:
            return value

        # Handle Blender IDPropertyArray / IDPropertyGroup
        if hasattr(value, "to_dict"):
            return sanitize(value.to_dict())

        # Handle lists/tuples
        if isinstance(value, (list, tuple)):
            return [sanitize(v) for v in value]

        # Handle dicts
        if isinstance(value, dict):
            return {k: sanitize(v) for k, v in value.items()}

        # Fallback for other objects
        return str(value)

    # Sanitize first to ensure json can handle it
    clean_data = sanitize(data)

    # Convert to a formatted JSON string
    return json.dumps(clean_data, indent=indent, ensure_ascii=False)


def apply_daz_character(character_filepath, target_mesh=None, morph_category="Custom"):
    print("DAZ bridge - apply_daz_character")
    """
    Imports a DAZ character file and applies its morphs/shapekeys to an existing mesh.
    
    WARNING: The target mesh MUST have the same vertex topology as the DAZ character
    (e.g., a Genesis 8 Female mesh). Applying to an arbitrary mesh will fail or corrupt.
    
    :param character_filepath: Absolute path to the .duf or .dbz character file
    :param target_mesh: The Blender mesh object to receive the morphs
    :param morph_category: Category for custom morphs (default "Custom")
    """
    target_mesh = target_mesh or bpy.context.active_object

    if not target_mesh or target_mesh.type != "MESH":
        raise ValueError("Target must be a valid mesh object")

    if not os.path.isfile(character_filepath):
        raise FileNotFoundError(f"Character file not found: {character_filepath}")

    directory = os.path.dirname(character_filepath)
    filename = os.path.basename(character_filepath)

    # Step 1: Import the character (this creates the figure and its morph data)
    # Use import_daz_manually to avoid automatic scene setup if desired
    result = bpy.ops.daz.import_daz_manually(
        directory=directory,
        files=[{"name": filename}],
        fitMeshes="DBZFILE",  # Best for characters with .dbz data
    )

    if "FINISHED" not in result:
        raise RuntimeError("Character import failed")

    # Step 2: Find the imported character mesh (the active mesh after import)
    # The importer typically makes the main figure the active object
    imported_mesh = bpy.context.active_object

    if not imported_mesh or imported_mesh.type != "MESH":
        raise RuntimeError("No mesh found after import")

    # Step 3: Transfer shapekeys from imported mesh to target mesh
    # Ensure target has a shape key basis
    if target_mesh.data.shape_keys is None:
        target_mesh.shape_key_add(name="Basis", from_mix=False)

    # Copy each shapekey from imported mesh to target
    if imported_mesh.data.shape_keys:
        for sk in imported_mesh.data.shape_keys.key_blocks:
            # Skip Basis (target already has one)
            if sk.name == "Basis":
                continue

            # Check if shapekey already exists on target
            if sk.name in target_mesh.data.shape_keys.key_blocks:
                existing = target_mesh.data.shape_keys.key_blocks[sk.name]
                existing.value = sk.value
            else:
                # Create new shapekey and copy coordinates
                new_sk = target_mesh.shape_key_add(name=sk.name, from_mix=False)
                new_sk.value = sk.value
                # Copy vertex positions
                for i, vert in enumerate(sk.data):
                    new_sk.data[i].co = vert.co

    # Step 4: Optionally clean up the imported character objects
    # (remove the temporary imported figure to avoid clutter)
    for obj in bpy.context.selected_objects:
        if obj != target_mesh:
            bpy.data.objects.remove(obj, do_unlink=True)

    return target_mesh


classes = (DAZ_OT_LoadPose, DAZ_OT_LoadClothingBrowser)


def register_daz_bridge():
    for cls in classes:
        register_class(cls)


def unregister_daz_bridge():
    for cls in classes:
        unregister_class(cls)

def sanitize_idprop(value):
    """
    Recursively convert Blender ID properties into JSON-serializable Python types.
    Handles IDPropertyGroup, IDPropertyArray, and basic types.
    """
    # Basic JSON-serializable types
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value

    # Handle IDPropertyArray / IDPropertyGroup (they behave like list/dict)
    if hasattr(value, "to_dict"):
        return sanitize_idprop(value.to_dict())

    # Handle lists/tuples
    if isinstance(value, (list, tuple)):
        return [sanitize_idprop(v) for v in value]

    # Handle dicts
    if isinstance(value, dict):
        return {k: sanitize_idprop(v) for k, v in value.items()}

    # Fallback for other iterables (e.g., Blender collections)
    if hasattr(value, "__iter__") and not isinstance(value, str):
        try:
            return [sanitize_idprop(v) for v in value]
        except TypeError:
            pass

    # Last resort: cast to string
    return str(value)


def save_daz_data_as_json(mesh_obj=None, directory=None):
    """
    Save all custom (DAZ importer) properties of a mesh object to a JSON file.

    :param mesh_obj: The mesh object (bpy.types.Object) to extract data from
    :param directory: Folder path where the JSON file will be saved
    """
    directory = bpy.path.abspath("//")  # Defaults to the current .blend folder

    # Get the active object
    mesh_obj = bpy.context.active_object

    if not mesh_obj or mesh_obj.type != "MESH":
        print("Provided object is not a mesh.")
        return

    if not os.path.isdir(directory):
        print(f"Directory does not exist: {directory}")
        return

    # Extract all custom properties (ID properties) from the object
    data = {}
    for key in mesh_obj.keys():  # noqa: SIM118
        # Skip Blender's internal underscore properties if desired
        if key.startswith("_"):
            continue
        data[key] = sanitize_idprop(mesh_obj[key])

    # Also extract from mesh data block if DAZ stores data there
    if mesh_obj.data:
        for key in mesh_obj.data.keys():  # noqa: SIM118
            if key.startswith("_"):
                continue
            # Prefix to avoid key collision with object properties
            data[f"mesh_data_{key}"] = sanitize_idprop(mesh_obj.data[key])

    if not data:
        print(f"No custom properties found on {mesh_obj.name}.")
        return

    # Use mesh name as filename
    filename = f"{mesh_obj.name}.json"
    filepath = os.path.join(directory, filename)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

    print(f"Saved DAZ data to: {filepath}")


def get_morph_list_from_DAZ_duf_file(duf_filepath):
    """
    Loads a DAZ .duf file and extracts the 'modifiers' list from the 'scene' node.

    :param duf_filepath: Absolute path to the .duf file
    :return: A list of modifier dictionaries, or an empty list if not found
    """

    # Can be an image. bend to duf
    duf_filepath = duf_filepath.split(".")[0] + ".duf"

    if not os.path.isfile(duf_filepath):
        raise FileNotFoundError(f"File not found: {duf_filepath}")

    try:
        data = load_duf_dsf_json(duf_filepath)
    except json.JSONDecodeError as e:
        # DAZ files occasionally have minor JSON syntax issues (like trailing commas).
        # If standard parsing fails, we can try a simple fallback.
        print(f"JSON Decode Error: {e}. Attempting fallback cleanup...")
        with open(duf_filepath, "r", encoding="utf-8") as f:
            raw_text = f.read()

        # A very basic cleanup for trailing commas before } or ]
        import re

        cleaned_text = re.sub(r",\s*([\]}])", r"\1", raw_text)

        try:
            data = json.loads(cleaned_text)
        except json.JSONDecodeError as e2:
            raise ValueError(f"Failed to parse .duf file even after cleanup: {e2}")

    # Navigate the structure to find "scene" -> "modifiers"
    scene_data = data.get("scene", {})

    if not isinstance(scene_data, dict):
        print("Warning: 'scene' node is not a dictionary.")
        return []

    modifiers = scene_data.get("modifiers", [])

    # Ensure it's returned as a list
    if isinstance(modifiers, dict):
        # If it's a single dictionary, wrap it in a list
        return [modifiers]
    elif isinstance(modifiers, list):
        return modifiers
    else:
        print(f"Warning: 'modifiers' is of unexpected type: {type(modifiers)}")
        return []


class DazFolderEnums(bpy.types.PropertyGroup):
    daz_characters:bpy.props.EnumProperty(
        name="Character source", description="Select", items=GENESIS_VERSION_TYPE
    ) # type: ignore
    daz_filetype:bpy.props.EnumProperty(
        name="Daz file type", description="Select", items=GENESIS_ITEM_TYPES
    ) # type: ignore

    daz_locations:bpy.props.EnumProperty(
        name="Select DAZ library",
        description="Go to DAZ setup to add folder if it is missing",
        items=get_daz_locations_callback,
    ) # type: ignore
