import bpy

from ..system.utils.blender_environment_functions import refresh_context_region_ui

from .. import core, memory
from ..DAZ_helpers.utils.selected_object_functions import make_active  # type: ignore
from ..memory import *

def deselect_all_keys(context):
    
    obj = context.object
    print(obj.name)
    shape_keys = obj.data.shape_keys
    key_blocks = shape_keys.key_blocks
    selections = shape_keys.shape_keys_tools.selections

    active_key = context.object.active_shape_key
    

    node:TreeNode=memory.tree.getNodeByName(active_key.name)

    if selections:
        for index, key in enumerate(key_blocks):
            if str(index) not in selections:
                # Skip this key, as it is not selected
                continue

            # Deselect item
            if str(index) in selections:
                core.key.select(index, False)

        selections.clear()


class OBJECT_OT_skp_shape_key_select(bpy.types.Operator):
    bl_idname = 'object.skp_shape_key_select'
    bl_label = core.strings['operators.ShapeKeySelect.bl_label']
    bl_description = "Use shift-click to select a row"
    bl_options = {'REGISTER', 'UNDO'}  # noqa: RUF012
    active_object_name: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore
    shapekey_name: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore
    _anchor:int
    mode: bpy.props.EnumProperty(
        items=(
            ('TOGGLE', "", ""),
            ('ALL', "", ""),
            ('NONE', "", ""),
            ('INVERSE', "", "")
        ),  # type: ignore
        options={'HIDDEN'})
    
    index: bpy.props.IntProperty(options={'HIDDEN'})  # type: ignore
    
    @classmethod
    def poll(cls, context):
        return context.object and context.object.data.shape_keys
    
    def execute(self, context):
       
        make_active(bpy.data.objects.get(self.active_object_name))

        obj = context.object
        print(obj.name)
        shape_keys = obj.data.shape_keys
        key_blocks = shape_keys.key_blocks
        selections = shape_keys.shape_keys_tools.selections

        active_key = context.object.active_shape_key
        

        node:TreeNode=memory.tree.getNodeByName(active_key.name)
        parent = node.getParent()
        
        is_active_folder=parent.hasChildren()
        
        descendants=[]
        if is_active_folder:
            descendants=memory.tree.getDescendantsNames(parent.name)
        
        if self.mode == 'TOGGLE':
            core.key.select(self.index, str(self.index) not in selections)
        elif self.mode == 'ALL':
            for index, key in enumerate(key_blocks):

                if descendants and key.name not in descendants:
                    # Skip this key, as it is not in our folder
                    continue

                if  tree.getNodeByName(key.name).hasChildren():
                    continue # Skip folders

                if str(index) not in selections:
                    core.key.select(index, True)
        elif self.mode == 'NONE':
            if selections:
                 for index, key in enumerate(key_blocks):
                    if str(index) not in selections:
                        # Skip this key, as it is not selected
                        continue

                    # Deselect item
                    if str(index) in selections:
                        core.key.select(index, False)
            else: # Not in folder
                selections.clear()

        elif self.mode == 'INVERSE':
            for index, key in enumerate(key_blocks):
                if descendants and key.name not in descendants:
                    # Skip this key, as it is not in our folder
                    continue
        
                core.key.select(index, str(index) not in selections)
        
        return {'FINISHED'}

    def invoke(self, context, event):
        obj = context.object
        if not obj or obj.type != 'MESH' or not obj.data.shape_keys:
            return {'CANCELLED'}

        if self.mode == 'NONE':
            self.execute(context)
            return {'FINISHED'}
        
        flatlist=memory.tree.getFlatlist()
        my_node=memory.tree.getNodeByName(self.shapekey_name)
        my_index=flatlist.index(my_node)


        # Mac friendly: Cmd on macOS, Ctrl elsewhere
        ctrl = event.ctrl or event.oskey

        if event.shift and OBJECT_OT_skp_shape_key_select._anchor is not None:
            anchor_index = OBJECT_OT_skp_shape_key_select._anchor
            

            lo, hi = sorted((anchor_index, my_index))
            for i in range(lo, hi + 1):
                node:TreeNode=flatlist[i]

                core.key.select(node.shapeKey, True)
                
        elif ctrl:
            core.key.select(my_node.shapeKey, not core.key.is_selected(node.shapeKey))
        else:
            # Normal click
            OBJECT_OT_skp_shape_key_select._anchor = my_index
            self.execute(context)

        refresh_context_region_ui(context)
        return {'FINISHED'}


class OBJECT_OT_skp_shape_key_deselect_all(bpy.types.Operator):
    bl_idname = 'object.shape_key_deselect_all'
    bl_label = "Deselect all shapekeys"
    bl_description = "Deselects all selected shapekeys"
    bl_options = {'REGISTER', 'UNDO'}  # noqa: RUF012
    active_object_name: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore
    shapekey_name: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore
    _anchor:int
    mode: bpy.props.EnumProperty(
        items=(
            ('TOGGLE', "", ""),
            ('ALL', "", ""),
            ('NONE', "", ""),
            ('INVERSE', "", "")
        ),  # type: ignore
        options={'HIDDEN'})
    
    index: bpy.props.IntProperty(options={'HIDDEN'})  # type: ignore
    
    @classmethod
    def poll(cls, context):
        return context.object and context.object.data.shape_keys
    
    def execute(self, context):
       
        
        deselect_all_keys(context)

        return {'FINISHED'}


class OBJECT_OT_skp_shape_key_bookmark(bpy.types.Operator):
    bl_idname = 'object.skp_shape_key_bookmark'
    bl_label = core.strings['operators.ShapeKeySelect.bl_label']
    bl_description = core.strings['operators.ShapeKeySelect.bl_description']
    bl_options = {'REGISTER', 'UNDO'}
    active_object_name: bpy.props.StringProperty(options={'HIDDEN'})  # type: ignore
    
    mode: bpy.props.EnumProperty(
        items=(
            ('TOGGLE', "", ""),
            ('ALL', "", ""),
            ('NONE', "", ""),
            ('INVERSE', "", "")
        ),  # type: ignore
        options={'HIDDEN'})  # type: ignore
    
    index: bpy.props.IntProperty(options={'HIDDEN'})  # type: ignore
    
    @classmethod
    def poll(cls, context):
        return context.object and context.object.data.shape_keys
    
    def execute(self, context):
       
        make_active(bpy.data.objects.get(self.active_object_name))

        obj = context.object
        print(obj.name)
        shape_keys = obj.data.shape_keys
        selections = shape_keys.shape_keys_tools.bookmarks

        print(selections)
        core.key.select_bookmark(self.index, str(self.index) not in selections)

        memory.tree.update()
        return {'FINISHED'}