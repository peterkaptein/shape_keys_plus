import bpy  # type: ignore

RESET_TR={ 
    "location":(0.0, 0.0, 0.0),
    "rotation_euler":(0.0, 0.0, 0.0),
    "scale":(1.0, 1.0, 1.0)
}

def set_object_transform(obj,new_values=RESET_TR):
    old_values={
        "location":obj.parent.location,
        "rotation_euler":obj.parent.rotation_euler,
        "scale":obj.parent.scale,
    }

    obj.parent.location = new_values["location"]
    obj.parent.rotation_euler =new_values["rotation_euler"]
    obj.parent.scale = new_values["scale"]

    return old_values



def set_parent_armature_position(obj, position_type='POSE'):
    """
    Sets the parent armature of a given object to either 'REST' or 'POSE' position.
    
    Parameters:
        obj (bpy.types.Object): The child mesh or object.
        position_type (str): Either 'POSE' or 'REST'.
    """
    # 1. Validate inputs
    if position_type not in {'POSE', 'REST'}:
        print("Error: position_type must be either 'POSE' or 'REST'")
        return False
        
    if not obj:
        print("Error: No object provided.")
        return False

    # 2. Find the parent armature
    armature_obj = None
    
    # Check regular parenting first
    if obj.parent and obj.parent.type == 'ARMATURE':
        armature_obj = obj.parent
    else:
        # If not directly parented, check for an active Armature Modifier
        arm_modifiers = [m for m in obj.modifiers if m.type == 'ARMATURE' and m.object]
        if arm_modifiers:
            armature_obj = arm_modifiers[0].object

    old_pose_pos=armature_obj.data.pose_position

    # 3. Apply the position state if found
    if armature_obj and armature_obj.type == 'ARMATURE':
        # The internal Blender data property is stored on the armature's data block (.data)
        armature_obj.data.pose_position = position_type
        print(f"Successfully set {armature_obj.name} to {position_type} position.")
        
        # Force a graph evaluation refresh so the viewport snaps instantly
        bpy.context.view_layer.update()
        return old_pose_pos
    else:
        print(f"No parent armature or armature modifier found for object: {obj.name}")
        return old_pose_pos

    return old_pose_pos
