import bl_ui
import bpy

from . import core, menus, operators, panels, properties
from .DAZ_bridge.DAZ_diffemorphic import *
from .DAZ_helpers.blender_collections.list_object_collections import *
from .DAZ_helpers.character._panel_character_settings import *
from .DAZ_helpers.clothing._panel_clothing_fitter import *
from .DAZ_helpers.filebrowser._panel_filesystem import *
from .DAZ_helpers.filesystem._presentation_file_browser_functions import (
    register_file_browser_functions,
)
from .DAZ_helpers.filesystem._presentation_list_classes import (
    register_daz_folders_lists,
    unregister_daz_folders_lists,
)
from .DAZ_helpers.filesystem.file_browser_classes import (
    register_file_browaer_data_models,
    unregister_file_browaer_data_models,
)
from .DAZ_helpers.ikgenerator._panel_bones_setup_ik import *
from .DAZ_helpers.ikmanager._panel_bones import *
from .DAZ_helpers.ikmanager._panel_issue_analyzer import registerIKissueScanner, unregisterIKissueScanner
from .DAZ_helpers.panel_main import *
from .DAZ_helpers.posing._panel_armature_IK import *
from .DAZ_helpers.shapekeys._panel_transfer_shapekeys import *
from .memory import *
from .menus.shape_key_other_context_menus import *
from .operators.rename_flipped_keys import (
    OBJECT_OT_flip_shapekey_drivers as FlipShapeKeyDrivers,
)
from .operators.shape_key_select import (
    OBJECT_OT_skp_shape_key_bookmark,
    OBJECT_OT_skp_shape_key_deselect_all,
)
from .panels import *
from .panels.armaturedrivers import (
    CustomPropertyItem,
    registerArmatureDriverPanel,
    unRegisterArmatureDriverPanel,
)
from .panels.mute_unmute_bind_button_box import *
from .utils.class_registration_functions import *
from .views.shape_keys_ui_list import *


class AddonPreferences(bpy.types.AddonPreferences):
    bl_idname = __name__
    
    def update_hide_default(self, context):
        if self.hide_default:
            bpy.utils.unregister_class(bl_ui.properties_data_mesh.DATA_PT_shape_keys)
        else:
            bpy.utils.register_class(bl_ui.properties_data_mesh.DATA_PT_shape_keys)
    
    def update_shape_key_icon(self, context):
        enum_items = bpy.types.UILayout.bl_rna.functions['prop'].parameters['icon'].enum_items
        self.shape_key_icon_page = enum_items.find(self.shape_key_icon) // 10 + 1
    
    hide_default: bpy.props.BoolProperty(
        name=core.strings['AddonPreferences.hide_default.name'],
        description=core.strings['AddonPreferences.hide_default.description'],
        default=True,
        update=update_hide_default) # type: ignore
    
    default_folder_icon_pair: bpy.props.IntProperty(
        name=core.strings['AddonPreferences.default_folder_icon_pair.name'],
        min=1,
        max=core.folder.icon_pairs[-1][-1],
        default=1) # type: ignore
    
    default_folder_swap_icons: bpy.props.BoolProperty(
        name=core.strings['AddonPreferences.default_folder_swap_icons.name'],
        default=False) # type: ignore
    
    shape_key_icon: bpy.props.EnumProperty(
        items=[
            (ei.identifier, ei.name, ei.description, ei.icon, ei.value) for
            ei in bpy.types.UILayout.bl_rna.functions['prop'].parameters['icon'].enum_items],
        default='NONE',
        update=update_shape_key_icon) # type: ignore
    
    shape_key_icon_page: bpy.props.IntProperty(
        min=1,
        max=len(range(0, len(bpy.types.UILayout.bl_rna.functions['prop'].parameters['icon'].enum_items), 10)),
        default=1) # type: ignore
    
    def draw(self, context):
        layout = self.layout
        icon_pair = core.folder.get_icon_pair(self.default_folder_icon_pair)
        
        row = layout.row()
        row.alignment = 'RIGHT'
        
        row.prop(
            data=self,
            property='hide_default',
            translate=False)
        
        row = layout.row()
        row.alignment = 'RIGHT'
        box = row.box()
        box.alignment = 'LEFT'
        box.label(
            text=core.strings['AddonPreferences.draw.label[Default Folder Icon]'],
            translate=False)
        
        box.menu(
            menu='OBJECT_MT_skp_folder_icon',
            text=icon_pair[2])
        
        box = box.box()
        row = box.row()
        row.alignment = 'CENTER'
        row.label(icon=icon_pair[self.default_folder_swap_icons])
        
        row.prop(
            data=self,
            property='default_folder_swap_icons',
            text="",
            icon='ARROW_LEFTRIGHT')
        
        row.label(icon=icon_pair[not self.default_folder_swap_icons])
        
        row = layout.row()
        row.alignment = 'RIGHT'
        box = row.box()
        box.alignment = 'CENTER'
        row = box.row(align=True)
        
        col = row.column()
        col.alignment = 'LEFT'
        col.label(
            text=core.strings['AddonPreferences.draw.label[Shape Key Icon]'],
            translate=False)
        
        col = row.column()
        col.popover(
            panel='DATA_PT_skp_shape_key_icon',
            text="",
            icon=self.shape_key_icon if self.shape_key_icon != 'NONE' else 'BLANK1')



classes = (    
    operators.DriverUpdate,
    operators.ActiveFolderIcon,
    operators.DefaultFolderIcon,
    operators.FolderMutate,
    operators.FolderToggle,
    operators.FolderUngroup,
    operators.ShapeKeyAdd,
    operators.ShapeKeyCopy,
    operators.ShapeKeyMirror,
    operators.ShapeKeyMove,
    operators.ShapeKeyParent,
    operators.ShapeKeyRemove,
    operators.ShapeKeySelect,
    operators.VariableAdd,
    operators.VariableCopy,
    operators.VariableMove,
    operators.VariableRemove,
    operators.SaveFolderStru,
    operators.RestoreFolderStru,
    operators.FixFolderStrue,
    operators.MirrorCopyShapeKeys,
    FlipShapeKeyDrivers,
    OBJECT_OT_skp_shape_key_bookmark,
    OBJECT_OT_skp_shape_key_deselect_all,

    menus.ShapeKeyParent,
    menus.ShapeKeyParentSelected,
    menus.FolderIcon,
    menus.FolderIconStandard,
    menus.FolderIconSpecial,
    menus.FolderIconMiscellaneous,
    menus.ShapeKeyAddContextMenu,
    menus.ShapeKeyAddContextMenuSelected,
    menus.ShapeKeyCopyContextMenu,
    menus.ShapeKeyCopyContextMenuSelected,
    menus.ShapeKeyRemoveContextMenu,
    menus.ShapeKeyRemoveContextMenuSelected,
    menus.ShapeKeyOtherContextMenu,
    menus.ShapeKeyOtherContextMenuSelected,
    MESH_MT_skp_shape_key_other_context_menu_folders,
    MESH_MT_skp_shape_key_other_context_menu_select,

    panels.ShapeKeysPlus,
    panels.ShapeKeyDriver,
    panels.ShapeKeyIcon,
    panels.CopyCustomization,
    CustomPropertyItem,

    properties.CopyCustomization,
    properties.KeyProperties,
    properties.SceneProperties,
    
    # views
    AddonPreferences,
    PK_MESH_UL_shape_keys_tools,
    PK_MESH_UL_shape_keys_tools_minimized,
)

print("Loaded Shape Keys Plus Addon")
def register():
    
    print("Registering Shape Keys Plus Addon")
    
    for cls in classes:
    
        register_class(cls)


    from bpy.props import (
                       PointerProperty,
                       )
    
    core.preferences = bpy.context.preferences.addons[__name__].preferences
    bpy.types.Scene.shape_keys_tools = PointerProperty(
        type=properties.SceneProperties, name=core.strings['Shape Keys+'])
    bpy.types.Key.shape_keys_tools = PointerProperty(
        type=properties.KeyProperties, name=core.strings['Shape Keys+'])
    
    default_panel_exists = hasattr(bpy.types, 'DATA_PT_shape_keys')
    
    if core.preferences.hide_default and default_panel_exists:
        try:
            bpy.utils.unregister_class(bl_ui.properties_data_mesh.DATA_PT_shape_keys)
        except RuntimeError:
            pass
    
    # Blender 2.79b, SKP v1.0.x
    if hasattr(bpy.types, 'OBJECT_PT_skp_shape_keys_tools'):
        bpy.utils.unregister_class(bpy.types.OBJECT_PT_skp_shape_keys_tools)
    
    # Blender 2.79b, SKP v1.1.x
    if hasattr(bpy.types, 'OBJECT_PT_shape_keys_tools'):
        bpy.utils.unregister_class(bpy.types.OBJECT_PT_shape_keys_tools)

    register_file_browaer_data_models()
    register_daz_folders_lists()
    register_DAZ_main_panel()
    register_daz_folders_panel()
    registerArmatureDriverPanel()
    register_clothingfitter_panel()
    register_transfer_shapekeys_panel()
    register_handle_shapekeys_buttonBox()
    register_transfer_shapekeys_panel()
    register_bones_setup_ik_panel()
    register_armature_ik_panel()
    register_character_settings_panel()
    register_bones_panel()
    register_daz_bridge()
    register_collection_browser()
    register_file_browser_functions()
    registerIKissueScanner()
    


def unregister():
    
    for cls in classes[::-1]:
        unregister_class(cls)
    
    default_panel_exists = hasattr(bpy.types, 'DATA_PT_shape_keys')
    
    if not default_panel_exists:
        bpy.utils.register_class(bl_ui.properties_data_mesh.DATA_PT_shape_keys)

    unregister_DAZ_main_panel()
    unRegisterArmatureDriverPanel()
    unregister_clothingfitter_panel()
    unregister_transfer_shapekeys_panel()
    unregister_handle_shapekeys_buttonBox()
    unregister_armature_ik_panel()
    unregister_character_settings_panel()
    unregister_bones_panel()
    unregister_daz_bridge()
    unregister_daz_folders_panel()
    unregister_collection_browser()
    unregister_bones_setup_ik_panel()
    unregister_daz_folders_lists()
    unregister_file_browaer_data_models()
    unregisterIKissueScanner()
