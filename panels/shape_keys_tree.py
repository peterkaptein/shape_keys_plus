import bpy  # type: ignore

from .. import core, memory
from ..DAZ_helpers.utils.checks_functions import is_armature
from ..panels.armaturedrivers import *
from ..panels.shape_key_driver import *
from ..system.utils.blender_ui_control_functions import (
    create_panel,
    draw_blender_controls,
)
from ..views.shape_keys_ui_list import *
from .mute_unmute_bind_button_box import *


def draw_header(context, layout,selections):
    header = layout.row()

    if not context.object.data:
        return
    
    cc = context.object.data.shape_keys.shape_keys_tools.copy_customization
    
    placement_box = header.box()
    col = placement_box.column()
    col.label(
        text=core.strings['panels.ShapeKeysPlus.draw.label[Placement]'],
        translate=False,
        icon='NLA_PUSHDOWN')
    
    col.separator()
    
    prop_data = core.settings.bl_rna.properties['shape_key_add_placement']
    
    col.prop_menu_enum(
        data=core.settings,
        property='shape_key_add_placement',
        text=core.strings['panels.ShapeKeysPlus.draw.prop_menu_enum[Add / Copy]'],
        translate=False,
        icon=prop_data.enum_items[core.settings.shape_key_add_placement].icon)
    
    prop_data = core.settings.bl_rna.properties['shape_key_parent_placement']
    
    col.prop_menu_enum(
        data=core.settings,
        property='shape_key_parent_placement',
        text=core.strings['panels.ShapeKeysPlus.draw.prop_menu_enum[Parent]'],
        translate=False,
        icon=prop_data.enum_items[core.settings.shape_key_parent_placement].icon)
    
    prop_data = core.settings.bl_rna.properties['shape_key_unparent_placement']
    
    col.prop_menu_enum(
        data=core.settings,
        property='shape_key_unparent_placement',
        text=core.strings['panels.ShapeKeysPlus.draw.prop_menu_enum[Unparent]'],
        translate=False,
        icon=prop_data.enum_items[core.settings.shape_key_unparent_placement].icon)
    
    hierarchy_box = header.box()
    col = hierarchy_box.column()
    col.label(
        text=core.strings['panels.ShapeKeysPlus.draw.label[Hierarchy]'],
        translate=False,
        icon='OUTLINER')
    
    col.separator()
    
    col.prop(
        data=core.settings,
        property='shape_key_auto_parent',
        icon='FILE_PARENT',
        toggle=True)
    
    col.prop(
        data=core.settings,
        property='shape_key_indent_scale',
        slider=True)


    col.prop(
        data=cc,
        property='greyout_non_selected_items',toggle=True)

    selection_box = header.box()
    col = selection_box.column()
    
    if selections:
        col.label(
            text=f"Mirror duplicate {str(len(selections))}",
            translate=False,
            icon='DUPLICATE')
    else:
        col.label(
            text="Mirror duplicate",
            translate=False,
            icon='DUPLICATE')
    
    col.separator()

    col.prop(
        data=cc,
        property='add_to_copies_folder',
        toggle=True)
    col.prop(
        data=cc,
        property='replacecopies',
        toggle=True)

def draw_directory_action_buttons(layout):
    if memory.tree.hasIssues()==False:
        
        row = layout.row()
        col = row.column(align=True)
        op = col.operator(
            operator='wm.sk_savestru',
            icon='FILE_TICK')

        col = row.column(align=True)
        op = col.operator(
            operator='wm.sk_restorestru',
            icon='EXPORT')  

        col = row.column(align=True)
        op = col.operator(
            operator='wm.sk_fixstru',
            icon='EXPORT') 

    if memory.tree.hasIssues(): 
        row = layout.row()
        col = row.column(align=True)
        op = col.operator(
            operator='wm.sk_fixstru',
            icon='EXPORT') 


def draw_value_box(layout,obj,shape_keys,active_index,active_key,enable_edit_value):
    if not active_key:
        layout.label(text="Select a shape key")
        return

    if shape_keys.use_relative:
        if active_index != 0:
            row = layout.row()
            row.active = enable_edit_value
            
            row.prop(
                data=active_key,
                property='value')
            
            split = layout.split()
            
            col = split.column(align=True)
            col.active = enable_edit_value
            
            col.label(
                text=core.strings['panels.ShapeKeysPlus.draw.label[Range]'],
                translate=False)
            
            col.prop(
                data=active_key,
                property='slider_min',
                text=core.strings['panels.ShapeKeysPlus.draw.label[Range Min]'],
                translate=False)
            
            col.prop(
                data=active_key,
                property='slider_max',
                text=core.strings['panels.ShapeKeysPlus.draw.label[Range Max]'],
                translate=False)
            
            col = split.column(align=True)
            col.active = enable_edit_value
            
            col.label(
                text=core.strings['panels.ShapeKeysPlus.draw.label[Relative To]'],
                translate=False)
            
            col.prop_search(
                data=active_key,
                property='vertex_group',
                search_data=obj,
                search_property='vertex_groups',
                text="")
            
            col.prop_search(
                data=active_key,
                property='relative_key',
                search_data=shape_keys,
                search_property='key_blocks',
                text="" )
        else:
            layout.prop(
                data=active_key,
                property='interpolation')
            
            row = layout.column()
            row.active = enable_edit_value
            
            row.prop(
                data=shape_keys,
                property='eval_time')

def draw_quick_options(layout,obj,shape_keys,enable_edit,enable_edit_value):
    split = layout.split(factor=0.5, align=False)
    
    row = split.row()
    row.enabled = enable_edit
    
    # row.prop(
    #     data=shape_keys,
    #     property='use_relative')
    
    row = split.row()
    row.alignment = 'RIGHT'
    
    
    sub = row.row(align=True).row(align=True)
    sub.active = enable_edit_value
    
    sub.prop(
        data=obj,
        property='show_only_shape_key',
        text="")
    
    sub.prop(
        data=obj,
        property='use_shape_key_edit_mode',
        text="")
    
    sub = row.row()
    
    if shape_keys.use_relative:
        sub.operator(
            operator='object.shape_key_clear',
            icon='X',
            text="")
    else:
        sub.operator(
            operator='object.shape_key_retime',
            icon='RECOVER_LAST',
            text="")
        
def is_swappable_shapekey_name(shapekey_name):
    """
    Determines if a given shape key name is eligible for swapping based on naming conventions.
    Returns True if the name contains '_L_' or '_R_' indicating it can be flipped.
    """

    return "_L_" in shapekey_name or "_R_" in shapekey_name or "_L." in shapekey_name or "_R." in shapekey_name or shapekey_name[-1] in ("L", "R")

def draw_rename_flipped_key(context,layout, active_key):
    if not active_key:
        return

    cc = context.object.data.shape_keys.shape_keys_tools.copy_customization

    # if is_swappable_shapekey_name(active_key.name):
    #     row.operator(
    #         operator='object.flip_shapekey_drivers',
    #         text="Flip Shape Key Drivers L<->R",
    #         translate=False,
    #         icon='FILE_REFRESH')
    # else:
    #     row.label(
    #         text="Shape Key name is not swappable",
    #         translate=False,
    #         icon='ERROR')
    #     row.label(
    #         text="(must contain '_L.' or '_R.', '_L_' or '_R_')",
    #         translate=False,
    #         )
    row = layout.row(align=True)
    col_left = row.column(align=True)
    col_right = row.column(align=True)

    col_left.operator(
        operator='object.mirrorcopy_shapekeys',
        translate=False,
        icon='FILE_REFRESH')

class DATA_PT_shape_keys_tools(bpy.types.Panel):
    bl_label = 'Shape Keys tree view'
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'data'

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon='EDITMODE_HLT')
                          
    @classmethod
    def poll(cls, context):
        obj = context.object
        valid_types = {'MESH', 'LATTICE', 'CURVE', 'SURFACE'}

        # Check if tree is based on current object, update flatlists
        if obj.type in valid_types:
            memory.tree.checkStatus()
        
        return obj and obj.type in valid_types
    
    def draw(self, context):
        draw_shapekey_list(self.layout, context)

def draw_shapekey_list(layout,context,has_header=True, selections=None):
    
    
    core.settings = context.scene.shape_keys_tools
    
    obj = context.object
    if is_armature(obj):
        layout.label(text="No shape keys found on armature.")
        return
    
    shape_keys = obj.data.shape_keys
    active_key = obj.active_shape_key
    active_index = obj.active_shape_key_index

    if not selections:
        selections = core.key.get_selected()
    
    is_active_folder = active_key and core.key.is_folder(active_key)

    enable_edit = obj.mode != 'EDIT'
    enable_edit_value = False
    
    if obj.show_only_shape_key is False:
        use_edit_mode = obj.type == 'MESH' and obj.use_shape_key_edit_mode
        
        if enable_edit or use_edit_mode:
            enable_edit_value = True

    if has_header:
        if panel := create_panel(layout,"my_unique_panel_aa", "List options", default_closed=True):
            draw_header(context,panel,selections)
    # draw_handle_shapekeys_buttonBox(self,context)
    # draw_directory_action_buttons(layout)
    draw_shapekey_list_box(layout, obj, active_key, selections)

    

    if not shape_keys:
        layout.label(
            text="No shape keys found on this object.",
            translate=False,
            icon='ERROR')
        return

    if panel := create_panel(layout,"my_unique_panel_ppaa", "Viewport",icon="VIEW3D", default_closed=True):
        draw_blender_controls(panel, context)
    #draw_quick_options(layout,obj,shape_keys,enable_edit,enable_edit_value)

    if is_active_folder:
        return
    
    if panel := create_panel(layout,"my_unique_panel_ppplpaa", "Shape key values",icon="EDITMODE_HLT", default_closed=True):
        draw_rename_flipped_key(context,panel, active_key)
        draw_value_box(panel,obj,shape_keys,active_index,active_key,enable_edit_value)

    if panel := create_panel(layout,"my_unique_panel_ppooplpaa", "Shape key drivers",icon="DRIVER", default_closed=True):
        draw_drivers(panel, context)

    if panel := create_panel(layout,"my_unique_panel_ppooplppaa", "SArmature drivers",icon="ARMATURE_DATA", default_closed=True):
        draw_armature_drivers(layout, context)
    
