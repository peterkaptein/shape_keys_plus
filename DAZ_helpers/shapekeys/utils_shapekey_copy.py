import re

from ..utils.checks_functions import (
    curves_have_matching_topology,
    meshes_have_same_topology,
)
from .shapekey_list_functions import get_selected_key_names


def copy_fcurve_keyframes(self, src_fcurve, tgt_fcurve):
    """Copy all keyframes from source fcurve to target fcurve."""
    # Clear existing keyframes
    while len(tgt_fcurve.keyframe_points) > 0:
        tgt_fcurve.keyframe_points.remove(tgt_fcurve.keyframe_points[0])
    
    # Copy each keyframe
    for kf in src_fcurve.keyframe_points:
        new_kf = tgt_fcurve.keyframe_points.insert(kf.co.x, kf.co.y)
        new_kf.interpolation = kf.interpolation
        new_kf.handle_left_type = kf.handle_left_type
        new_kf.handle_right_type = kf.handle_right_type
        new_kf.handle_left = kf.handle_left
        new_kf.handle_right = kf.handle_right
    
    # Copy fcurve properties
    tgt_fcurve.extrapolation = src_fcurve.extrapolation
    tgt_fcurve.color_mode = src_fcurve.color_mode
    tgt_fcurve.color = src_fcurve.color


def get_or_create_fcurve(self, action, data_path, array_index=0, target_data=None):
    """Get existing fcurve or create a new one - compatible with Blender 4.x and 5.0+"""
    # Try to find existing fcurve
    fcurves = get_action_fcurves(action)
    for fc in fcurves:
        if fc.data_path == data_path and fc.array_index == array_index:
            return fc
    
    # Need to create new fcurve
    # Blender 5.0+ - check for layers first (5.0 has both layers and fcurves attributes)
    if hasattr(action, 'layers'):
        # Get or create a layer
        if len(action.layers) == 0:
            layer = action.layers.new(name="Layer")
        else:
            layer = action.layers[0]
        
        # Get or create a keyframe strip
        if len(layer.strips) == 0:
            strip = layer.strips.new(type='KEYFRAME')
        else:
            strip = layer.strips[0]
        
        # Get or create channelbag (requires a slot in Blender 5.0)
        if len(strip.channelbags) > 0:
            channelbag = strip.channelbags[0]
        else:
            # Need to create a slot for the channelbag
            if len(action.slots) == 0:
                # For shape keys, use 'KEY' id_type
                # Use target_data name if available, otherwise use a default name
                slot_name = target_data.name if (target_data and hasattr(target_data, 'name')) else "ShapeKeys"
                slot = action.slots.new(name=slot_name, id_type='KEY')
            else:
                slot = action.slots[0]
            
            channelbag = strip.channelbags.new(slot)
        
        # Create the fcurve in the channelbag
        return channelbag.fcurves.new(data_path, index=array_index)
    
    # Blender 4.x - direct fcurves access
    if hasattr(action, 'fcurves'):
        return action.fcurves.new(data_path, index=array_index)
    
    return None


def copy_shapekeys(self, source_object, target_object, overwrite_existing, active_only=True):
    is_curve = False #(target_object.type == 'CURVE')
    target_data = target_object.data

    src=source_object

    print("Meshes same topology: copy_shapekeys")

    selected_key_names=get_selected_key_names(source_object)

    print("Selected keys:",selected_key_names)

    # Validate curve topology if target is a curve
    if is_curve:
        
        if src.type != 'CURVE':
            self.report({'ERROR'}, f"'{src.name}' is not a curve but target is a curve.")
            return {'CANCELLED'}
        if not curves_have_matching_topology(src.data, target_data):
            self.report({'ERROR'},
                f"'{src.name}' does not have the same spline structure as target '{target_object.name}'.")
            return {'CANCELLED'}
    else:
        # Mesh: vertex count check
        
        if src.type != 'MESH':
            self.report({'ERROR'}, f"'{src.name}' is not a mesh but target is a mesh.")
            return {'CANCELLED'}
        if not meshes_have_same_topology(source_object,target_object):
            self.report({'ERROR'},
                f"'{source_object.name}' has a different vertex count.")
            return {'CANCELLED'}

    # Create Basis if missing
    if target_data.shape_keys is None:
        target_object.shape_key_add(name="Basis", from_mix=False)

    target_keys = target_data.shape_keys
    copied_count = 0

    src_object =source_object
    src_data = src_object.data
    if src_data.shape_keys is None:
        self.report({'WARNING'}, f"'{src_object.name}' has no shapekeys.")
        return

    src_keys = src_data.shape_keys

    selected_key_names=get_selected_key_names(source_object)

    for src_block in src_keys.key_blocks:
        if src_block.name == "Basis":
            continue
        if active_only and src_block.name not in selected_key_names:
            continue

        # Skip if already exists
        if not overwrite_existing and src_block.name in target_keys.key_blocks:
            continue

        # Create shapekey on target
        if src_block.name in target_keys.key_blocks:
            new_block = target_keys.key_blocks[src_block.name]
        else:
            new_block = target_object.shape_key_add(name=src_block.name, from_mix=False)

        # Copy properties
        new_block.slider_min = src_block.slider_min
        new_block.slider_max = src_block.slider_max
        new_block.value = src_block.value
        new_block.mute = src_block.mute

        # Copy deformation data

        if is_curve:
            # Curve
            for s_src, s_tgt in zip(src_data.splines, target_data.splines):
                if s_src.type == 'BEZIER':
                    for pt_src, pt_tgt in zip(s_src.bezier_points, s_tgt.bezier_points):
                        pt_idx = pt_src.index if hasattr(pt_src, 'index') else pt_tgt.index
                        new_block.data[pt_idx].co = src_block.data[pt_idx].co
                        new_block.data[pt_idx].handle_left = src_block.data[pt_idx].handle_left
                        new_block.data[pt_idx].handle_right = src_block.data[pt_idx].handle_right
                else:
                    for pt_src, pt_tgt in zip(s_src.points, s_tgt.points):
                        pt_idx = pt_src.index if hasattr(pt_src, 'index') else pt_tgt.index
                        new_block.data[pt_idx].co = src_block.data[pt_idx].co
        else:
            # Mesh
            for i, vert in enumerate(src_block.data):
                new_block.data[i].co = vert.co

        copied_count += 1

    self.report({'INFO'}, f"Copied {copied_count} shapekey(s) to '{target_object.name}'.")

def transfer_shapekey_animation(key_src,action_tgt,key_tgt,active_only):
    if key_src is None:
        return
    if key_src.animation_data is None or key_src.animation_data.action is None:
        return

    copied_curves=0
    skipped_curves=0

    action_src = key_src.animation_data.action
    
    # Get all fcurves from source
    src_fcurves = get_action_fcurves(action_src)

    for src_fcurve in src_fcurves:
        # Only process shapekey fcurves
        if not src_fcurve.data_path.startswith('key_blocks'):
            continue

        # Extract shapekey name
        match = re.match(r'key_blocks\["(.+?)"\]\.value', src_fcurve.data_path)
        if not match:
            continue

        key_name = match.group(1)

        # Check if key exists in source
        if key_name not in key_src.key_blocks:
            skipped_curves += 1
            continue

        # Skip if active_only and key is muted
        if active_only and key_src.key_blocks[key_name].mute:
            skipped_curves += 1
            continue

        # Check if key exists in target
        if key_name not in key_tgt.key_blocks:
            skipped_curves += 1
            continue
        # Get or create target fcurve
        data_path = f'key_blocks["{key_name}"].value'
        tgt_fcurve = get_or_create_fcurve(action_tgt, data_path, src_fcurve.array_index, key_tgt)
        
        if tgt_fcurve is None:
            skipped_curves += 1
            continue 

        # Copy keyframes
        try:
            copy_fcurve_keyframes(src_fcurve, tgt_fcurve)
            copied_curves += 1
        except Exception as e:
            skipped_curves += 1

    # For Blender 5.0, ensure the slot is properly bound to the target shape_keys
    if hasattr(action_tgt, 'slots') and len(action_tgt.slots) > 0:
        slot = action_tgt.slots[0]
        if hasattr(key_tgt.animation_data, 'action_slot_handle'):
            key_tgt.animation_data.action_slot_handle = slot.handle


def get_action_fcurves(action):
    """
    Get F-Curves from an action in a version-compatible way.
    Blender 5.0+ uses a layered animation system with channelbags, while 4.x uses fcurves directly.
    """
    if action is None:
        return []
    
    # Blender 5.0+ has a layered animation system
    # Check for layers first, as 5.0 may have both 'layers' and 'fcurves' attributes
    if hasattr(action, 'layers') and len(action.layers) > 0:
        fcurves_list = []
        for layer in action.layers:
            for strip in layer.strips:
                for channelbag in strip.channelbags:
                    fcurves_list.extend(channelbag.fcurves)
        return fcurves_list
    
    # Blender 4.x - direct fcurves access
    if hasattr(action, 'fcurves'):
        return action.fcurves
    
    return []


def find_fcurve(action, data_path):
    """
    Find an F-Curve by data_path in a version-compatible way.
    """
    if action is None:
        return None
    
    # Use get_action_fcurves which already handles version detection
    fcurves = get_action_fcurves(action)
    for fcurve in fcurves:
        if fcurve.data_path == data_path:
            return fcurve
    
    return None


def remove_fcurve(action, fcurve):
    """
    Remove an F-Curve from an action in a version-compatible way.
    """
    if action is None or fcurve is None:
        return
    
    # Blender 4.x
    if hasattr(action, 'fcurves') and hasattr(action.fcurves, 'remove'):
        action.fcurves.remove(fcurve)
        return
    
    # Blender 5.0+ - need to find which strip contains this fcurve
    if hasattr(action, 'layers'):
        for layer in action.layers:
            if hasattr(layer, 'strips'):
                for strip in layer.strips:
                    if hasattr(strip, 'fcurves') and fcurve in strip.fcurves:
                        strip.fcurves.remove(fcurve)
                        return
