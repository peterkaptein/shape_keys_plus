from ...memory import *
from ...system.utils.blender_modfier_driver_functions import remove_named_modifier
from .object_position_rotation_functions import (
    set_object_transform,
    set_parent_armature_position,
)
from .shapekey_baking_functions import (
    create_shapekey_from_surface_deform,
)
from .shapekey_folderstrucure_functions import (
    handle_parent_child_relationship,
    replicate_folder_structure,
)
from .shapekey_list_functions import get_selected_key_names, mute_all_shapekeys
from .shapekey_properties_drivers_functions import *
from .shapekey_surfacedeform_functions import (
    add_surfaceDeform_to_target,
    add_triangulate_to_surfaceDeform_source,
    mute_all_modifiers,
    unmute_modifiers,
)
from .utils_shapekey_copy import *


def transfer_shapekeys(self,source_obj,target_obj, overwrite_existing=True, copy_folder_structure=True):
    # Transfer active / non-muted keys

    print("Transfer sk from:",source_obj.name,"To:",target_obj.name)

    overwrite_existing= copy_folder_structure=True
    # 1: Are objects of same type?

    # Transfer shapekey data via deformer
    transfer_selected_shapekeys(self, source_obj, target_obj, overwrite_existing, copy_folder_structure)


def transfer_selected_shapekeys(self,source_object,target_obj, overwrite_existing=True, copy_folder_structure=True):
    source_tree=PkTree()
    dest_tree:PkTree=PkTree()

    source_tree.checkStatus(source_object)
    dest_tree.checkStatus(target_obj)

    # source_tree.fixFolderParents()

    if dest_tree.rootNode.hasParents():
        print("Rootnode has parent")
        dest_tree.rootNode.parent=None

    # transfer object drivers if they do not exist
    copy_all_missing_object_properties_and_drivers(source_object, target_obj)
    copy_all_missing_object_properties_and_drivers(source_object.parent, target_obj.parent)

    # Transfer shape keys
    shape_key_list=transfer_selected_shapekeys_via_surface_deform_on_target(self,source_object, target_obj, overwrite_existing)

    print("Transfer keys:",shape_key_list)

    for copied_shapekey in shape_key_list:
        
        original_sk_name=copied_shapekey["original_name"]
        copied_sk_name=copied_shapekey["copy_name"]
        copied_shape_key=copied_shapekey["copied_shape_key"]
        source_node:TreeNode=source_tree.getNodeByName(original_sk_name)

        if copy_folder_structure or True:
            # start from root
            replicate_folder_structure(source_object, source_node, dest_tree)

        # Create proper parent/child relationship
        handle_parent_child_relationship(source_node, dest_tree, copied_shape_key, copied_sk_name)

        copy_and_bind_shapekey_driver(source_object, target_obj, 
                                      shapekey_name=original_sk_name,
                                      copied_sk_name=copied_sk_name)


    # Ensure all is processed
    dest_tree.mark_dirty()
    dest_tree.update()
    dest_tree.saveTree()

    # Make sure changes are reflected in Blender data-panel
    memory.tree.refresh()

#################################################################
# HELPER FUNCTIONS
    

def transfer_selected_shapekeys_via_surface_deform_on_target(self, source_object, target_obj, overwrite_existing):
    print("=============================================================================")
    print("Meshes different topology: transfer_shapekeys_via_surface_deform_on_target")
    

    selected_key_names=get_selected_key_names(source_object)

    # Make sure we always work from aligned base-meshes
    source_mutestate=mute_all_shapekeys(source_object)
    target_mutestate=mute_all_shapekeys(target_obj)
    set_parent_armature_position(source_object,"REST")
    set_parent_armature_position(target_obj,"REST")

    muted_modifiers=mute_all_modifiers(source_object)

    old_target_location=set_object_transform(target_obj)
    old_source_location=set_object_transform(source_object)

    print("transfer SK from ",source_object.name,source_object.location,"to", target_obj.name)

    add_triangulate_to_surfaceDeform_source(source_object) # needed to avoid errors when binding surface deform
    modifier_name=add_surfaceDeform_to_target(source_object,target_obj)

    # Create Basis, if missing
    if target_obj.data.shape_keys is None:
        target_obj.shape_key_add(name="Basis", from_mix=False)

    target_keys = target_obj.data.shape_keys
    copied_count = 0

    src_keys = source_object.data.shape_keys

    print("Selected keys:",selected_key_names)


    # Create shapekey on target
    shape_key_name_list=create_shapekey_from_surface_deform(source_object,target_obj,selected_key_names,overwrite_existing)

    # restore_shapekeys_mutestate(source_object,source_mutestate)
    # restore_shapekeys_mutestate(target_obj,target_mutestate)
    set_parent_armature_position(source_object,"POSE")
    set_parent_armature_position(target_obj,"POSE")
    remove_named_modifier(target_obj, modifier_name)
    
    set_object_transform(target_obj,old_target_location)
    set_object_transform(source_object,old_source_location)

    unmute_modifiers(muted_modifiers)

    self.report({'INFO'}, f"Copied {copied_count} shapekey(s) to '{target_obj.name}'.")

    return shape_key_name_list

