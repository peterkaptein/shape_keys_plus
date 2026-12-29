import bpy

from ...system.utils.blender_vertex_group_functions import (
    get_face_count,
    get_reduced_face_count,
)
from ..shapekeys.shapekey_constants import BAKED_BODYSHAPE_NAME
from ..shapekeys.shapekey_list_functions import get_all_shapekeys
from ..shapekeys.shapekey_remove_functions import remove_shapekey
from ..shapekeys.shapekey_surfacedeform_functions import add_triangulate_to_surfaceDeform_source
from ..utils.checks_functions import armature_has_child_by_name
from ..utils.selected_object_functions import get_selected_mesh
from .clothing_parenting_functions import parent_clothing_item_to_character
from .clothing_wrap_functions import (
    add_triangulate_modifier,
    wrap_and_bind_clothing_around_character,
)

# Material preset definitions based on Blender community standards.
# Stiffness/damping values follow the common "cotton baseline" pattern and
# scale up for heavier/stiffer fabrics. Leather values are informed by
# community cloth setups for stiff, barely-stretchy materials[citation:8].
MATERIAL_PRESETS = {
    "cotton": {
        "mass": 0.3,
        "tension_stiffness": 15.0,
        "compression_stiffness": 15.0,
        "shear_stiffness": 5.0,
        "bending_stiffness": 0.5,
        "tension_damping": 5.0,
        "compression_damping": 5.0,
        "body_shapeshear_damping": 5.0,
        "bending_damping": 0.5,
        "air_damping": 1.0,
        "self_friction": 5.0,
        "impulse_clamping": 0.5,
        "collision_distance": 0.015,
    },
    "denim": {
        "mass": 0.6,
        "tension_stiffness": 40.0,
        "compression_stiffness": 40.0,
        "shear_stiffness": 20.0,
        "bending_stiffness": 8.0,
        "tension_damping": 10.0,
        "compression_damping": 10.0,
        "shear_damping": 10.0,
        "bending_damping": 2.0,
        "air_damping": 1.0,
        "self_friction": 10.0,
    },
    "leather": {
        "mass": 0.8,
        "tension_stiffness": 80.0,
        "compression_stiffness": 80.0,
        "shear_stiffness": 80.0,
        "bending_stiffness": 80.0,
        "tension_damping": 25.0,
        "compression_damping": 25.0,
        "shear_damping": 25.0,
        "bending_damping": 10.0,
        "air_damping": 1.0,
        "self_friction": 15.0,
    },
    "silk": {
        "mass": 0.15,
        "tension_stiffness": 8.0,
        "compression_stiffness": 8.0,
        "shear_stiffness": 2.0,
        "bending_stiffness": 0.1,
        "tension_damping": 2.0,
        "compression_damping": 2.0,
        "shear_damping": 2.0,
        "bending_damping": 0.1,
        "air_damping": 1.0,
        "self_friction": 1.0,
    },
}

MATERIAL_ENUMS = [
    ("cotton", "Cotton", ""),
    ("denim", "Denim", ""),
    ("leather", "Leather", ""),
    ("silk", "Silk", ""),
]


def find_first_cloth_modifier(obj):
    for mod in obj.modifiers:
        if mod.type == "CLOTH":
            return mod
    return None


def find_first_decimate_modifier(obj):
    for mod in obj.modifiers:
        if mod.type == "DECIMATE":
            return mod
    return None


def find_first_shrinkwrap_modifier(obj):
    for mod in obj.modifiers:
        if mod.type == "SHRINKWRAP":
            return mod
    return None


def find_first_triangulate_modifier(obj):
    for mod in obj.modifiers:
        if mod.type == "TRIANGULATE":
            return mod
    return None


def find_first_armature_modifier(obj):
    for mod in obj.modifiers:
        if mod.type == "ARMATURE":
            return mod
    return None


def clear_clothing_modifiers(obj, my_mod=None):

    cloth_mods = [mod for mod in obj.modifiers if mod.type == "CLOTH"]

    for mod in cloth_mods:
        if mod != my_mod:
            obj.modifiers.remove(mod)


def create_cloth_simulation(
    obj,
    material_preset="cotton",
    dforce_influence_group="dForce Influence",
    dforce_pin_group="dForce pin",
    use_self_collision=False,
):
    if material_preset not in MATERIAL_PRESETS:
        raise ValueError(
            f"Unknown material preset '{material_preset}'. "
            f"Available: {list(MATERIAL_PRESETS.keys())}"
        )

    material_preset = MATERIAL_PRESETS[material_preset]

    assure_collision_shell(get_selected_mesh())

    bpy.context.view_layer.objects.active = obj
    if obj.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    cloth_simulator = find_first_cloth_modifier(obj)

    # Remove all, except our modifier
    clear_clothing_modifiers(obj, my_mod=cloth_simulator)

    if not cloth_simulator:
        cloth_simulator = obj.modifiers.new(name="Cloth", type="CLOTH")

    # Get settings and collision
    settings = cloth_simulator.settings
    collision = cloth_simulator.collision_settings

    # Apply material preset values
    for key, value in material_preset.items():
        if hasattr(settings, key):
            print(f"Setting '{key}'={value} on '{cloth_simulator.name}'")
            setattr(settings, key, value)

    # Stability settings (community-recommended for reliable simulation)
    settings.quality = 4
    collision.collision_quality = 4
    collision.distance_min = 0.0015

    # Vertex group assignments
    set_dforce_pin(obj, settings, dforce_pin_group)
    set_cloth_property_weights(obj, cloth_simulator, dforce_influence_group)
    set_cloth_rest_shape_key(obj, cloth_simulator, shape_key_name=BAKED_BODYSHAPE_NAME)

    collision.use_self_collision = use_self_collision
    collision.self_distance_min = 0.015
    collision.self_friction = material_preset["self_friction"]
    collision.impulse_clamp = 0.5

    # Stiffness floor to avoid numerical instability on soft presets
    settings.tension_stiffness = max(settings.tension_stiffness, 5.0)
    settings.compression_stiffness = max(settings.compression_stiffness, 5.0)
    settings.shear_stiffness = max(settings.shear_stiffness, 2.0)
    settings.bending_stiffness = max(settings.bending_stiffness, 0.2)

    return cloth_simulator


def set_dforce_pin(obj, settings, dforce_pin):
    if dforce_pin:
        if dforce_pin in obj.vertex_groups:
            settings.vertex_group_mass = dforce_pin
            settings.pin_stiffness = 1.0
        else:
            print(f"Warning: pin group '{dforce_pin}' not found on {obj.name}")


def set_cloth_property_weights(obj, cloth_simulator, dforce_influence):

    if not dforce_influence or not (dforce_influence in obj.vertex_groups):
        print(f"Warning: influence group '{dforce_influence}' not found on {obj.name}")
        return

    if cloth_simulator is None:
        raise ValueError("No Cloth modifier")

    settings = cloth_simulator.settings

    # Enable stiffness scaling (required to use property weight groups)
    settings.pin_stiffness = 1

    # Assign the same vertex group to all stiffness property weights
    settings.vertex_group_structural_stiffness = dforce_influence
    settings.vertex_group_shear_stiffness = dforce_influence
    settings.vertex_group_bending = dforce_influence


def set_cloth_rest_shape_key(obj, cloth_simulator, shape_key_name=BAKED_BODYSHAPE_NAME):

    return  # Does not work yet

    if cloth_simulator is None:
        print(f"No Cloth modifier found on '{obj.name}'")
        return None

    # Check shape keys exist
    if not obj.data.shape_keys:
        print(f"'{obj.name}' has no shape keys")
        return None

    # Look up the shape key by name
    shape_key = obj.data.shape_keys.key_blocks.get(shape_key_name)
    if shape_key is None:
        print(f"Shape key '{shape_key_name}' not found on '{obj.name}'")
        return None

    # Assign to the cloth modifier's rest shape key
    cloth_simulator.settings.rest_shape_key = shape_key

    return shape_key


def assure_collision_shell(source_obj):
    collision_shell = add_collision_shell(source_obj)
    assure_collision_constraint(collision_shell)


def assure_collision_constraint(
    obj, thickness_inner=0.0019, thickness_outer=0.002, cloth_friction=5.0, damping=1
):
    # Reuse an existing Collision modifier if present
    mod = None
    for m in obj.modifiers:
        if m.type == "COLLISION":
            mod = m
            break

    if mod is None:
        mod = obj.modifiers.new(name="Collision", type="COLLISION")

    # Collision settings live on obj.collision (CollisionSettings)
    obj.collision.thickness_inner = thickness_inner
    obj.collision.thickness_outer = thickness_outer
    obj.collision.cloth_friction = cloth_friction
    obj.collision.damping = damping
    obj.collision.absorption = 0.8

    return mod


def get_collision_name(obj):
    return f"{obj.name}_collision"


def add_collision_shell(source_obj):
    shell_name = get_collision_name(source_obj)

    # Chekc if we have it alrready
    collision_shell = armature_has_child_by_name(source_obj.parent, shell_name)
    if collision_shell:
        return collision_shell

    # Create copy and set parent
    collision_shell = create_decimated_copy(source_obj, shell_name)

    wrap_and_bind_clothing_around_character(source_obj, collision_shell)
    parent_clothing_item_to_character(collision_shell, source_obj)

    return collision_shell


def create_decimated_copy(source_obj, collision_name, ratio=0.1):
    if source_obj is None or source_obj.type != "MESH":
        raise ValueError("Input object must be a valid mesh.")

    # Duplicate the object and its mesh data
    new_obj = source_obj.copy()
    new_obj.data = source_obj.data.copy()
    new_obj.name = collision_name

    # Link the new object to the current scene collection
    bpy.context.collection.objects.link(new_obj)

    # Clean it up
    remove_all_modifiers(new_obj)
    remove_all_shapekeys(new_obj)

    # Add and configure the Decimate modifier
    decimate_mod = new_obj.modifiers.new(name="Decimate", type="DECIMATE")
    decimate_mod.decimate_type = "UNSUBDIV" # COLLAPSE is better for reducing polygons, but will make clothing explode
    decimate_mod.ratio = ratio
    decimate_mod.iterations=3
    decimate_mod.use_collapse_triangulate = True

    add_triangulate_to_surfaceDeform_source(new_obj)

    return new_obj


def remove_all_modifiers(obj):
    for mod in list(obj.modifiers):
        obj.modifiers.remove(mod)


def remove_all_shapekeys(obj):
    # remove all SK from copy
    shapekeys = get_all_shapekeys(obj)
    for shapekey in shapekeys:
        remove_shapekey(obj, shapekey.name)


#####################################


def draw_clothing_sim_input_settings(context, layout, item):

    # Va;ues
    cloth_simulator = find_first_cloth_modifier(item)
    decimate = find_first_decimate_modifier(item)
    shrinkwrap = find_first_shrinkwrap_modifier(item)
    triangulate = find_first_triangulate_modifier(item)
    armature = find_first_armature_modifier(item)

    if armature:
        ne = ""
        row = layout.row()
        row.alert = False
        if armature.show_viewport and cloth_simulator and cloth_simulator.show_viewport:
            ne = "(Not needed with cloth sim)"

        if (
            cloth_simulator
            and not cloth_simulator.show_viewport
            and not armature.show_viewport
        ):
            ne = "(Required without cloth sim)"
            row.alert = True

        row.prop(armature, "show_viewport", text=f"Use armature {ne}", toggle=False)

    if cloth_simulator:
        layout.label(text="Simulation settings:")
        settings = cloth_simulator.settings
        collision = cloth_simulator.collision_settings
        layout.prop(
            cloth_simulator,
            "show_viewport",
            text="Use clothing simulation",
            toggle=False,
        )
        if cloth_simulator.show_viewport:
            layout.prop(settings, "quality", text="Simulation quality", toggle=False)
            layout.prop(
                collision, "collision_quality", text="Collision quality", toggle=False
            )

    if shrinkwrap or decimate or triangulate:
        layout.label(text="Quality / speed:")

    if shrinkwrap:
        layout.prop(
            shrinkwrap, "show_viewport", text="Better fit: Shrinkwrap", toggle=False
        )

    if triangulate:
        layout.prop(
            triangulate,
            "show_viewport",
            text="Smoother folds: triangulate",
            toggle=False,
        )

    if decimate:
        layout.prop(
            decimate,
            "show_viewport",
            text="Faster simulation: reduce polygons",
            toggle=False,
        )
        if decimate.show_viewport:
            if decimate.decimate_type == "COLLAPSE":
                layout.prop(decimate, "ratio")
            else:
                layout.prop(decimate, "iterations")

        layout.label(
            text=f"Polygons: from {get_face_count(item, context)} to {get_reduced_face_count(item, context)}"
        )
