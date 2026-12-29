import json  # noqa: I001
import os

import bpy # type: ignore
import mathutils # type: ignore
from ..utils.ik_control_snap_functions import snap_all_ik_children_to_fk
from bl_ext.user_default.import_daz import api as import_daz # type: ignore
from mathutils import Matrix # type: ignore

from ...system.utils.blender_refresh_functions import recalculate_meshes
from ..utils.selected_object_functions import get_selected_mesh


def export_pose_to_json(armature_obj, filepath):
    """
    Exports the current pose of an armature to a JSON file.
    Saves the matrix_basis of each pose bone, which captures
    location/rotation/scale relative to the bone's rest pose.
    """
    if not armature_obj or armature_obj.type != 'ARMATURE':
        print("Error: Please select an Armature object.")
        return

    pose_data = {}
    for pbone in armature_obj.pose.bones:
        # matrix_basis is a 4x4 matrix; convert it to a flat list of 16 floats
        # for easy JSON serialization.
        matrix_basis_flat = [val for row in pbone.matrix_basis for val in row]
        pose_data[pbone.name] = matrix_basis_flat

    # Ensure the directory exists before writing
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(pose_data, f, indent=2)
    
    print(f"Pose exported to: {filepath}")

def import_pose_from_json(armature_obj, filepath):
    """
    Imports a pose from a JSON file and applies it to the armature.
    Restores the matrix_basis of each pose bone from the saved data.
    """
    if not armature_obj or armature_obj.type != 'ARMATURE':
        print("Error: Please select an Armature object.")
        return

    if not os.path.exists(filepath):
        print(f"Error: File not found: {filepath}")
        return

    with open(filepath, 'r', encoding='utf-8') as f:
        pose_data = json.load(f)

    for bone_name, flat_matrix in pose_data.items():
        pbone = armature_obj.pose.bones.get(bone_name)
        if not pbone:
            print(f"Warning: Bone '{bone_name}' not found in armature. Skipping.")
            continue
        
        # Reconstruct the 4x4 matrix from the flat list
        # mathutils.Matrix can accept a list of rows, so we slice it back.
        rows = [flat_matrix[i:i+4] for i in range(0, 16, 4)]
        matrix = Matrix(rows)
        
        # Apply the local transform
        pbone.matrix_basis = matrix

    # Update the viewport to reflect changes
    bpy.context.view_layer.update()
    print(f"Pose imported from: {filepath}")




def export_armature_pose_to_json(armature_obj, filename="armature_pose.json", custom_path=None):
    """
    Extracts the pose from an armature, serializes it to JSON format, 
    and saves it to an external file.
    
    Parameters:
        armature_obj (bpy.types.Object): The source armature object.
        filename (str): The desired output filename.
        custom_path (str, optional): Absolute folder path. If None, saves next to the .blend file.
    """
    # 1. Validation checks
    if not armature_obj or armature_obj.type != 'ARMATURE':
        print("Error: Provided object is not a valid armature.")
        return False

    # 2. Extract and sanitize the pose bone data into standard Python types
    pose_data = {}
    for pbone in armature_obj.pose.bones:
        pose_data[pbone.name] = {
            'location': list(pbone.location),
            'rotation_mode': pbone.rotation_mode,
            'scale': list(pbone.scale),
            # Convert mathutils structures to native lists or keep them as null
            'rotation_euler': list(pbone.rotation_euler) if pbone.rotation_mode == 'XYZ' else None,
            'rotation_quaternion': list(pbone.rotation_quaternion) if pbone.rotation_mode == 'QUATERNION' else None,
            'rotation_axis_angle': list(pbone.rotation_axis_angle) if pbone.rotation_mode == 'AXIS_ANGLE' else None
        }

    # 3. Determine the destination directory path
    if custom_path:
        target_dir = custom_path
    else:
        # Fallback to the active project folder if no custom track is passed
        if not bpy.data.is_saved:
            print("Error: Blender file must be saved first to use relative project paths!")
            print("Alternative: Explicitly provide an absolute folder string to 'custom_path'.")
            return False
        target_dir = bpy.path.abspath("//")

    # Combine directory track with the filename
    full_file_path = os.path.join(target_dir, filename)

    # 4. Serialize to a formatted JSON string and write to disk
    try:
        with open(full_file_path, 'w', encoding='utf-8') as file:
            json.dump(pose_data, file, indent=4)
        print(f"Successfully exported pose metrics to: {full_file_path}")
        return True
    except Exception as e:
        print(f"Failed to write JSON pose data to disk: {e}")
        return False


def import_and_apply_pose_from_json(armature_obj, filename="genesis_8_a_pose.json", custom_path=None):
    """
    Loads a JSON pose file from disk, parses it, and applies the transformations
    directly to the specified armature object.
    
    Parameters:
        armature_obj (bpy.types.Object): The target armature object to pose.
        filename (str): The filename of the JSON pose data.
        custom_path (str, optional): Absolute folder path. If None, looks next to the .blend file.
    """
    # 1. Validation checks
    if not armature_obj or armature_obj.type != 'ARMATURE':
        print("Error: Target object must be a valid armature.")
        return False

    # 2. Determine file directory track
    if custom_path:
        target_dir = custom_path
    else:
        if not bpy.data.is_saved:
            print("Error: Blender file must be saved first to resolve relative project paths!")
            return False
        target_dir = bpy.path.abspath("//")

    full_file_path = os.path.join(target_dir, filename)

    # 3. Read and parse the JSON file
    if not os.path.exists(full_file_path):
        print(f"Error: Pose file not found at: {full_file_path}")
        return False

    try:
        with open(full_file_path, 'r', encoding='utf-8') as file:
            pose_data = json.load(file)
    except Exception as e:
        print(f"Failed to read or parse JSON file: {e}")
        return False

    # 4. Enforce active Pose evaluation status on the armature data block
    armature_obj.data.pose_position = 'POSE'

    # 5. Map the parsed list values back into valid Blender mathutils structures
    for pbone in armature_obj.pose.bones:
        if pbone.name in pose_data:
            bone_data = pose_data[pbone.name]
            
            # Restore structural spatial tracking variables
            pbone.rotation_mode = bone_data['rotation_mode']
            pbone.location = mathutils.Vector(bone_data['location'])
            pbone.scale = mathutils.Vector(bone_data['scale'])
            
            # Reconstruct the precise orientation type based on the recorded flag
            if pbone.rotation_mode == 'XYZ' and bone_data['rotation_euler']:
                pbone.rotation_euler = mathutils.Euler(bone_data['rotation_euler'])
                
            elif pbone.rotation_mode == 'QUATERNION' and bone_data['rotation_quaternion']:
                pbone.rotation_quaternion = mathutils.Quaternion(bone_data['rotation_quaternion'])
                
            elif pbone.rotation_mode == 'AXIS_ANGLE' and bone_data['rotation_axis_angle']:
                pbone.rotation_axis_angle = bone_data['rotation_axis_angle']
        else:
            # Notice if a specific bone is missing from the file template
            print(f"Notice: Bone '{pbone.name}' was not found in the pose data file. Skipping.")

    # 6. Force a scene graph update to instantly snap the joints in the viewport
    bpy.context.view_layer.update()
    print(f"Successfully loaded and applied pose file from: {full_file_path}")
    return True

def get_pose_files_callback(self, context):
    items = []
    
    # Ensure the Blender file is saved first so we can check its directory
    if not bpy.data.is_saved:
        return [('NONE', "Save your .blend file first", "Folder location unavailable")]
        
    blend_dir = bpy.path.abspath("//")
    
    try:
        # Filter files in the directory that end with '.json'
        files = [f for f in os.listdir(blend_dir) if f.lower().endswith('.json')]
        
        if not files:
            return [('NONE', "No JSON files found", "Place pose files next to this .blend")]
            
        # Build the enum tuples: (Identifier, UI Label, Tooltip/Description)
        for i, file_name in enumerate(files):
            items.append((file_name, file_name, f"Load configuration data from {file_name}"))
            
    except Exception as e:
        return [('ERROR', f"Error reading files: {str(e)}", "")]
        
    return items



def import_daz_pose(pose_file_path):
    """
    Imports a Daz pose from a .duf file and applies it to the active armature.
    Requires the Diffeomorphic DAZ Importer add-on to be installed and enabled.

    :param pose_file_path: Absolute path to the .duf pose file.
    """
    # Check if the add-on is available
    if not hasattr(bpy.ops.daz, "import_pose"):
        print("Error: Diffeomorphic DAZ Importer add-on is not installed or enabled.")
        return

    # Ensure an armature is selected and active
    armature = bpy.context.active_object
    if not armature or armature.type != "ARMATURE":
        print("Error: Please select an armature first.")
        return

    # 1. Get the absolute path(s) for the Daz file(s)
    # The function expects a list of relative paths, but we provide an absolute one.
    abspaths = import_daz.get_absolute_paths([pose_file_path])

    # 2. Tell the importer which file(s) to use
    import_daz.set_selection(abspaths)

    # 3. Call the operator to import the pose
    # You can pass import options as keyword arguments if needed (e.g., affect_scale=True)
    bpy.ops.daz.import_pose()

    print(f"Pose imported from: {pose_file_path}")

    recalculate_meshes()
    target_object = get_selected_mesh()
    snap_all_ik_children_to_fk(target_object.parent)
