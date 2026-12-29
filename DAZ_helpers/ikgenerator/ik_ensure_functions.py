import bmesh  # type: ignore
import bpy

from ..utils.checks_functions import get_root_bone_name, is_armature, is_root_bone  # type: ignore
from ..utils.color_functions import hex_to_rgba
from ..utils.object_creation_functions import create_object_from_mesh_name
from .classes_ik_definition_data import ik_definition
from .ik_constraint_functions import (
    copy_bone_constraints_to_IK_constraints,
)
from .ik_driver_functions import add_ik_object_visibility_driver
from .ik_find_get_functions import get_ik_control_object
from .ik_naming_functions import (
    get_IK_object_name,
    get_rotate_bone_name,
)
from .ik_object_proprty_functions import set_object_visibility


def ensure_IK_basecontrol(bodypart: ik_definition):

    control_name = f"IK_CTRL_move.{bodypart.body_subset or bodypart.body_part}"

    create_IK_icosphere(
        name=control_name,
        subdivisions=2,
        diameter_cm=bodypart.get_size(),
        hex_color=bodypart.get_color(),
    )

    return control_name


def create_IK_icosphere(name, subdivisions=2, diameter_cm=3.0, hex_color="#FFFFFF"):
    # Convert 3 cm diameter to meters radius (Blender default unit = 1m)
    radius_m = (diameter_cm / 100.0) / 2.0

    # 1. Create a new Mesh data-block and Object with the exact same name
    mesh = bpy.data.meshes.new(name=name)
    obj = bpy.data.objects.new(name=name, object_data=mesh)

    # Link the object to the active scene collection
    bpy.context.collection.objects.link(obj)

    # 2. Build the Icosphere geometry using BMesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(
        bm,
        subdivisions=subdivisions,
        radius=radius_m,
    )

    # set smooth
    for face in bm.faces:
        face.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    # 3. Set Viewport Color using the hex value
    rgba = hex_to_rgba(hex_color)

    # Sets Object Viewport Display color (visible when Viewport Shading Color is set to 'Object')
    obj.color = rgba

    # Also assign a material with matching Viewport Display color (visible in default 'Material' shading)
    mat = bpy.data.materials.new(name=f"{name}_Mat")
    mat.diffuse_color = rgba
    if mat.use_nodes and "Principled BSDF" in mat.node_tree.nodes:
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba
    obj.data.materials.append(mat)

    return obj


def ensure_IK_control_object(
    armature, controlled_bone_name, IKCTRL_parent_bone, parent_collection, body_part:ik_definition
):
    if not controlled_bone_name:
        return 
    
    control_name = get_IK_object_name(controlled_bone_name,body_part.body_part_name)
    basecontrol_name = ensure_IK_basecontrol(body_part)
    ik_control_object = get_ik_control_object(parent_collection, control_name)

    if not ik_control_object:
        # First time
        ik_control_object = create_object_from_mesh_name(
            basecontrol_name, control_name, parent_collection
        )
        copy_bone_constraints_to_IK_constraints(armature, controlled_bone_name)

        add_ik_object_visibility_driver(ik_control_object, armature)

    # Link control object to armature and parent bone
    ik_control_object.parent = armature

    if not body_part.is_root_bone:
        ik_control_object.parent_type = "BONE"
        ik_control_object.parent_bone = IKCTRL_parent_bone

    set_object_visibility(ik_control_object)

    return ik_control_object

def ensure_child_bone_local_y(
    armature_obj,
    parent_bone_name,
    lock_ik_rotation=True,
    child_bone_name=None,
    length=0.2,
    from_tail=True,
    connect=True,
):
    child_bone_name=get_root_bone_name(parent_bone_name)
    ensure_child_bone_local_xyz(
        armature_obj,
        parent_bone_name,
        lock_ik_rotation,
        child_bone_name,
        length,
        from_tail,
        connect,
        direction="y"
    )
    return child_bone_name

def ensure_child_bone_local_z(
    armature_obj,
    parent_bone_name,
    lock_ik_rotation=True,
    child_bone_name=None,
    length=0.2,
    from_tail=True,
    connect=True,
):
    return ensure_child_bone_local_xyz(
        armature_obj,
        parent_bone_name,
        lock_ik_rotation,
        child_bone_name,
        length,
        from_tail,
        connect,
        direction="z"
    )

def ensure_child_bone_local_xyz(
    armature_obj,
    parent_bone_name,
    lock_ik_rotation=True,
    child_bone_name=None,
    length=0.2,
    from_tail=True,
    connect=True,
    direction="z"
):
    """
    Creates a child bone extruded 90 degrees along the parent bone's local X-axis.

    :param armature_obj: The Armature object.
    :param parent_bone_name: Name of the parent bone.
    :param child_bone_name: Name for the newly created child bone.
    :param length: Length of the new child bone in Blender units.
    :param from_tail: If True, starts at parent's tail; if False, starts at parent's head.
    :param connect: If True (and from_tail=True), sets use_connect = True on the child bone.
    """
    print(f"panel_bones_setup_ik - ensure_child_bone_local_x on: '{parent_bone_name}'")

    if not armature_obj or armature_obj.type != "ARMATURE":
        print("Provided object is not an Armature.")
        return None

    if not child_bone_name:
        child_bone_name = get_rotate_bone_name(parent_bone_name)

    # Ensure the armature is active and switch to Edit Mode
    bpy.context.view_layer.objects.active = armature_obj
    previous_mode = armature_obj.mode

    if previous_mode != "EDIT":
        bpy.ops.object.mode_set(mode="EDIT")

    edit_bones = armature_obj.data.edit_bones
    parent_bone = edit_bones.get(parent_bone_name)

    if not parent_bone:
        bpy.ops.object.mode_set(mode=previous_mode)
        print(f"Parent bone '{parent_bone_name}' not found.")
        return child_bone_name

    # Check if we already did this
    if child_bone_name in edit_bones:
        bpy.ops.object.mode_set(mode=previous_mode)
        print(f"Rotaiton  bone '{child_bone_name}' already exisrts")
        # Done
        return child_bone_name


    # Create the new edit bone
    child_bone = edit_bones.new(child_bone_name)
    if direction!="y":
        child_bone.parent = parent_bone
    else:# base bone
        parent_bone.parent=child_bone


    # Determine start point (parent tail or parent head)
    start_pos = parent_bone.tail.copy() if from_tail else parent_bone.head.copy()
    child_bone.head = start_pos

    if direction=="y":
        # Extrude 90 degrees along the parent's normalized local Z-axis
        child_bone.tail = start_pos + (parent_bone.y_axis.normalized() * length)

    if direction=="z":
        # Extrude 90 degrees along the parent's normalized local Z-axis
        child_bone.tail = start_pos + (parent_bone.z_axis.normalized() * length)
    # parent_bone.x_axis.normalized = sideways
    # parent_bone.y_axis.normalized = up
    # parent_bone.z_axis.normalized = front

    # Optionally align the child's roll to match the parent's orientation
    child_bone.roll = parent_bone.roll

    # Connect to parent tail if requested
    if from_tail and connect and not is_root_bone(child_bone_name):
        child_bone.use_connect = True

    # Restore the previous mode (e.g., POSE or OBJECT)
    bpy.ops.object.mode_set(mode=previous_mode)

    child_bone = armature_obj.pose.bones.get(child_bone_name)

    if child_bone:
        child_bone.lock_ik_x = True
        child_bone.lock_ik_y = True
        child_bone.lock_ik_z = True
        
        # Assure it sticks
        child_bone.lock_rotation = (True, True, True)
        
    print(f"Rotation  bone '{child_bone_name}' created")

    return child_bone_name



def ensure_ik_control_constraint(
    armature, bone_name, target, chain_count=2, pole_target=None
):
    """
    Create an IK constraint on a pose bone, skipping if one already exists.

    :param armature: Armature object
    :param bone_name: Name of the pose bone to constrain
    :param target: Target object (usually an Empty or another armature)
    :param chain_count: Number of bones in the IK chain
    :param pole_target: Optional pole target object
    :return: The IK constraint (existing or newly created), or None on error
    """
    if not is_armature(armature):
        print(f"{armature.name} is not an armature")
        return

    pbone = armature.pose.bones.get(bone_name)
    if pbone is None:
        print(f"Bone '{bone_name}' not found")
        return

    # Check for an existing IK constraint
    for con in pbone.constraints:
        if con.type == "IK":
            print(f"IK constraint already exists on '{bone_name}': {con.name}")
            con.name = "IK"
            con.target = target
            con.chain_count = chain_count
            if pole_target is not None:
                con.pole_target = pole_target

            # Done
            return con

    # Not existing: Create a new IK constraint
    con = pbone.constraints.new(type="IK")
    con.name = "IK"
    con.target = target
    con.chain_count = chain_count
    if pole_target is not None:
        con.pole_target = pole_target

    return con

def ensure_copy_location_constraint(
    armature, bone_name, target
):
    """
    Create an IK constraint on a pose bone, skipping if one already exists.

    :param armature: Armature object
    :param bone_name: Name of the pose bone to constrain
    :param target: Target object (usually an Empty or another armature)
    :param chain_count: Number of bones in the IK chain
    :param pole_target: Optional pole target object
    :return: The IK constraint (existing or newly created), or None on error
    """
    if not is_armature(armature):
        print(f"{armature.name} is not an armature")
        return

    pbone = armature.pose.bones.get(bone_name)
    if pbone is None:
        print(f"Bone '{bone_name}' not found")
        return

    # Check for an existing IK constraint
    for con in pbone.constraints:
        if con.type == 'COPY_LOCATION':
            print(f"IK constraint already exists on '{bone_name}': {con.name}")
            con.name = "Copy Location"
            con.target = target
           
            # Done
            return con

    # Not existing: Create a new IK constraint
    con = pbone.constraints.new(type='COPY_LOCATION')
    con.name = "Copy Location"
    con.target = target


    return con