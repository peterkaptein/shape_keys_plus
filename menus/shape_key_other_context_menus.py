import bpy

from .. import core
from ..panels.mute_unmute_bind_button_box import *
from ..memory import *

class MESH_MT_skp_shape_key_other_context_menu(bpy.types.Menu):
    bl_label = core.strings['menus.ShapeKeyOtherContextMenu.bl_label']
    
    def draw(self, context):
        layout = self.layout
        selections = core.key.get_selected()

        
        if selections:
            row = layout.row()
            
            row.menu(
                menu='MESH_MT_skp_shape_key_other_context_menu_selected',
                text=core.strings['Selected (%s)'] % len(selections),
                translate=False,
                icon='CHECKBOX_HLT')
            
            layout.separator()
        
        active_key = context.object.active_shape_key
        is_active_folder = active_key and core.key.is_folder(active_key)

        if active_key:
            row = layout.row()
            row.enabled = not selections
            
            row.menu(
                menu='OBJECT_MT_skp_shape_key_parent',
                text=core.strings['menus.ShapeKeyOtherContextMenu.draw.menu[Set Parent...]'],
                translate=False,
                icon='FILE_PARENT')
          

        armature=context.object.parent
        col=layout.column()
        col.label(text="Transfer to target(s):")
        col.operator("object.shapekey_transfer", icon="DUPLICATE")
        col.operator(operator="wm.sk_copyfolders",icon="FILE_FOLDER")  

        col.label(text="Visibility/cleanup/duplicate:")
        col.operator(
            operator='object.mirrorcopy_shapekeys',
            translate=False,
            text="Mirror-copy selected shape keys",
            icon='PASTEFLIPDOWN')
        if armature:
            if isMuteToggled():
                col.operator(operator="wm.sk_toggledisable",text='Unmute shape keys',icon="HIDE_OFF") # eye open
            else:
                col.operator(operator="wm.sk_toggledisable",text='Mute all shape keys',icon="HIDE_ON") # eye closed
        col.operator(operator="object.shapekey_muted_zero",icon="PROP_OFF")


        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Select all in folder",
            translate=False,
            icon='ADD')
    
        op.mode = 'ALL'
        op.active_object_name=tree.get_active_object().name
        
        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Clear all selections",
            translate=False,
            icon='REMOVE')
        
        op.mode = 'NONE'
        op.active_object_name=tree.get_active_object().name
        
        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Inverse selections in folder",
            translate=False,
            icon='ARROW_LEFTRIGHT')
        
        op.mode = 'INVERSE'  

        col.label(text="Store:")
        col.operator(operator="wm.sk_save_settings",icon="FILE_TICK")
        col.operator(operator="wm.sk_restore",icon="EXPORT")  

        col.label(text="Fix:")
        col.operator(operator="wm.sk_link_armature",icon="ARMATURE_DATA")
        col.operator(
            operator='wm.sk_fixstru',
            icon='EXPORT') 
        
        # row.operator(
        #     operator='object.join_shapes',
        #     icon='COPY_ID')

class MESH_MT_skp_shape_key_other_context_menu_folders(bpy.types.Menu):
    bl_label = core.strings['menus.ShapeKeyOtherContextMenu.bl_label']
    
    def draw(self, context):
        layout = self.layout
        selections = core.key.get_selected()

        active_key = context.object.active_shape_key
        is_active_folder = active_key and core.key.is_folder(active_key)
        
        if active_key:
            row = layout.row()
            # row.enabled = not selections
            
            row.menu(
                menu='OBJECT_MT_skp_shape_key_parent',
                text=core.strings['menus.ShapeKeyOtherContextMenu.draw.menu[Set Parent...]'],
                translate=False,
                icon='FILE_PARENT')
        
        row = layout.row()
        row.enabled = not selections
        
        if is_active_folder:
            row.menu(
                menu='OBJECT_MT_skp_folder_icon',
                icon='COLOR')
        
        row = layout.row()
        row.enabled = not selections
        
      
        col=layout.column()
        col.label(text="Select:")
        col=layout.column()
        col.enabled=is_active_folder

        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Select all in folder",
            translate=False,
            icon='ADD')
        op.mode = 'ALL'
        op.active_object_name=tree.get_active_object().name
        
        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Clear all selections",
            translate=False,
            icon='REMOVE')
        
        op.mode = 'NONE'
        op.active_object_name=tree.get_active_object().name
        
        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Inverse selections in folder",
            translate=False,
            icon='ARROW_LEFTRIGHT')
        
        op.mode = 'INVERSE'  

        col=layout.column()
        col.label(text="Folder structure:")
        col.operator(
            operator='wm.sk_savestru',
            icon='FILE_TICK')
        col.operator(
            operator='wm.sk_restorestru',
            icon='EXPORT')  

        col.label(text="Fix:")
        col.operator(
            operator='wm.sk_fixstru',
            icon='EXPORT') 

        row = layout.row()
        row.enabled = not selections
        
        # row.operator(
        #     operator='object.join_shapes',
        #    

class MESH_MT_skp_shape_key_other_context_menu_selected(bpy.types.Menu):
    bl_label = core.strings['menus.ShapeKeyOtherContextMenu.bl_label']
    
    def draw(self, context):
        layout = self.layout
        
        layout.menu(
            menu='OBJECT_MT_skp_shape_key_parent_selected',
            text=core.strings['menus.ShapeKeyOtherContextMenu.draw.menu[Set Parent...]'],
            translate=False,
            icon='FILE_PARENT')
        
        op = layout.operator(
            operator='object.skp_shape_key_mirror',
            text=core.strings['menus.ShapeKeyOtherContextMenu.draw.operator[Mirror Shape Key]'],
            translate=False,
            icon='ARROW_LEFTRIGHT')
        
        op.select = True
        op.use_topology = False
        
        op = layout.operator(
            operator='object.skp_shape_key_mirror',
            text=core.strings['menus.ShapeKeyOtherContextMenu.draw.operator[Mirror Shape Key (Topology)]'],
            translate=False,
            icon='ARROW_LEFTRIGHT')
        
        op.select = True
        op.use_topology = True



# ===========================================
# ONLY SELECT, NO COPY ETC
class MESH_MT_skp_shape_key_other_context_menu_select(bpy.types.Menu):
    bl_label = core.strings['menus.ShapeKeyOtherContextMenu.bl_label']
    tree_name=TREE_SK_TRANSFER_NAME
    
    def draw(self, context):
        layout = self.layout
        col=layout.column()
        tree:PkTree=get_tree(self.tree_name)

        col.label(text="Select:")
        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Select all in folder",
            translate=False,
            icon='ADD')
    
        op.mode = 'ALL'
        op.active_object_name=tree.get_active_object().name
        
        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Clear all selections",
            translate=False,
            icon='REMOVE')
        
        op.mode = 'NONE'
        op.active_object_name=tree.get_active_object().name
        
        op = col.operator(
            operator='object.skp_shape_key_select',
            text="Inverse selections in folder",
            translate=False,
            icon='ARROW_LEFTRIGHT')
        
        op.mode = 'INVERSE'
        op.active_object_name=tree.get_active_object().name

        # row.operator(
        #     operator='object.join_shapes',
        #     icon='COPY_ID')
