import bpy

from .. import core, memory
from ..DAZ_helpers.utils.checks_functions import is_mesh
from ..DAZ_helpers.utils.shapekey_functions import ensure_shapekeys
from ..memory import *
from ..system.utils.string_functions import ensure_utf8_name


def update(self, context):
    memory.tree.update()

class PK_MESH_shape_keys_tools():
    minimized=False
    tree_name=TREE_SHARED_NAME

    use_filter_show=True

    # New approach:
    # 1: Tree is leading and rendered
    # 2: Shape keys are part of tree-data, or queried via tree / Blender object model
    # 3: We render the shape keys, but use the tree from memory as data for the rendered tree
    # 4: No sorting and so on takes place for the shape keys. Why would you?

    tree:PkTree=None

    def draw_item(self, context, layout, data, shapeKey, icon, sourceObject, active_propname, index=0, flt_flag=0):

        tree:PkTree=None
        tree = self.tree = memory.trees[self.tree_name] #or memory.tree

        sourceObject=tree.get_active_object()
        if not tree or not sourceObject or not is_mesh(sourceObject):
            # The active tree hasn't been created yet, for some reason.
            # Hopefully it will exist on the next call.
            return

        ensure_shapekeys(sourceObject)
        # Has it parents?
 
        # selected keys is updated by filter-function
        multipleKeysSelected=tree.getShapekeysAreSelected()
  
        ensure_utf8_name(shapeKey) # Sometimes Blender or the old code fucks up: "UnicodeDecodeError: 'utf-8' codec can't decode byte 0xff in position 0: invalid start byte"
        thisItemIsBookmarked = shapeKey and tree.keyIsBookmarked(shapeKey.name)
        thisItemIsSelected = shapeKey and tree.keyIsSelected(shapeKey.name)
        # Show [o] as selector if parents are selected / in a selected folder
        parentIsSelected = shapeKey and tree.getAncesterIsSelected(shapeKey.name) # bool([p for p in parentNames if p in selections])
        
        treeNode:TreeNode=None
        
        if shapeKey:
            treeNode=tree.getNodeByName(shapeKey.name)
        else:
            return

        if not treeNode:
            print("Treenode not found:",shapeKey.name, "in: '",sourceObject.name, 
                  "' for tree:",self.tree_name, 
                  "with Tree node count:",len(self.tree.getFlatlist()))
            return

        use_edit_mode = sourceObject.use_shape_key_edit_mode and sourceObject.type == 'MESH'
        
        frame = layout.row(align=True)


        cc = sourceObject.data.shape_keys.shape_keys_tools.copy_customization

        frame_active=thisItemIsSelected or not multipleKeysSelected or not cc.greyout_non_selected_items

        # Disable if others are selected
        frame.active = frame_active
        
        # Indentation for folders
        # Check if this shape key belongs to a folder.
        if treeNode.hasParents():
            spacing = treeNode.indent * core.settings.shape_key_indent_scale

            # if not treeNode.isFolder:
            #     spacing+=4

            # Get the number of folders this shape key is stacked in.
            for _ in range(spacing ):
                # Use the customizable folder indentation.
                frame.separator(factor=1)

        if treeNode.isFolder:
            op = frame.operator(
                operator='object.skp_folder_toggle',
                text="",
                icon=core.folder.get_active_icon(shapeKey),
                emboss=False)

            op.index = index
            
            frame.prop(
                data=shapeKey,
                property='name',
                text="",
                emboss=False)
        else:
            frame.label(
                text="",
                icon="DOT")
            
            frame.prop(
                data=shapeKey,
                property='name',
                text="",
                emboss=False,
                icon=core.preferences.shape_key_icon)
        
        buttons = layout.row(align=True)
        buttons.alignment = 'RIGHT'
        
        if (shapeKey.mute and not thisItemIsSelected and not frame_active) or (sourceObject.mode == 'EDIT' and not use_edit_mode):
            buttons.active = False
        
        if multipleKeysSelected and not frame_active:
            buttons.active = False

        # VALUE, MUTE
        if not self.minimized:
                    
            if index > 0 and treeNode.isFolder:
                if thisItemIsBookmarked:
                    icon = 'SOLO_ON'
                else:
                    icon = 'SOLO_OFF'
                
                op = buttons.operator(
                    operator='object.skp_shape_key_bookmark',
                    text="",
                    icon=icon,
                    emboss=False)
                
                op.index = index
                op.active_object_name=sourceObject.name
        
            if treeNode.isFolder:
                op = buttons.operator(
                    operator='object.skp_folder_ungroup',
                    text="",
                    icon='TRASH',
                    emboss=False)

                op.index = index
            else:
            
                vrow = buttons.row()
                vrow.active = not multipleKeysSelected or multipleKeysSelected and thisItemIsSelected
                vrow.scale_x = 0.66
                
                if bpy.app.version < (2, 92):
                    vrow.prop(data=shapeKey, property='value', text="", emboss=False)
                else:
                    if bpy.app.version >= (3, 0):
                        vrow.emboss = 'NONE_OR_STATUS'
                    elif bpy.app.version >= (2, 92):
                        vrow.emboss = 'UI_EMBOSS_NONE_OR_STATUS'
                    
                    vrow.prop(data=shapeKey, property='value', text="")
                
                buttons.prop(
                    data=shapeKey,
                    property='mute',
                    text="",
                    icon='HIDE_OFF',
                    emboss=False)

        # SELECT
        if index > 0:
            if thisItemIsSelected:
                icon = 'CHECKBOX_HLT'
            elif parentIsSelected:
                icon = 'SNAP_FACE_CENTER'
            else:
                icon = 'CHECKBOX_DEHLT'
      
            op = buttons.operator(
                operator='object.skp_shape_key_select',
                text="",
                icon=icon,
                emboss=False)
            
            op.index = index
            op.mode = 'TOGGLE'
            op.active_object_name=sourceObject.name
            op.shapekey_name=shapeKey.name
    
    def draw_filter(self, context, layout):
        tree = memory.trees[self.tree_name] or memory.tree
        
        row = layout.row()
        
        subrow = row.row(align=True)
        
        subrow.label(text="Find:")
        subrow.prop(
            data=self,
            property='filter_name',
            text="")
        
        icon = 'ZOOM_OUT' if self.use_filter_invert else 'ZOOM_IN'
        
        subrow.prop(
            data=self,
            property='use_filter_invert',
            text="",
            icon=icon)
        
        icon = 'FILE_FOLDER'
        
        subrow.prop(
            data=core.settings,
            property='show_filtered_folder_contents',
            text="",
            icon=icon)
        
        subrow = row.row(align=True)

        icon = 'SOLO_ON'
        
        subrow.prop(
            data=core.settings,
            property='shape_key_limit_to_favorites',
            text="",
            icon=icon)
        # SELECTED
        icon = 'CHECKBOX_DEHLT'
        if tree and tree.getShapekeysAreSelected():
            icon = 'CHECKBOX_HLT'
        
        subrow.prop(
            data=core.settings,
            property='show_selected',
            text="",
            icon=icon)
        
        subrow = row.row(align=True)
        
        icon = 'HIDE_OFF'
        
        subrow.prop(
            data=core.settings,
            property='shape_key_limit_to_active',
            text="",
            icon=icon)
        
        if core.settings.shape_key_limit_to_active:
            subrow.prop(
                data=core.settings,
                property='filter_active_threshold',
                text="")
            
            icon = 'TRIA_LEFT' if core.settings.filter_active_below else 'TRIA_RIGHT'
            
            subrow.prop(
                data=core.settings,
                property='filter_active_below',
                text="",
                icon=icon)
    
    def filter_items(self, context, obj, propname):
        
        # Assure we are up to date
        
        tree:PkTree =memory.trees[self.tree_name] or memory.tree

        # use self reference, to assure we stay in same scope
        tree.checkStatus(tree.get_active_object())
    
        # The list is based on data[propertyname]
        # The filter then builds an indexed list per item to state "show"/"hide"

        flt_flags = []
        flt_name_flags = []
        flt_neworder=[]


        key_blocks = obj.key_blocks
        helper_funcs = bpy.types.UI_UL_list
        filtering_by_name = False

        bookmarkedShapeKeys=tree.bookmarkedShapeKeys
        
        

        # Only if we have the same amount
        if len(key_blocks)==len(tree.shapeKeyTreeOrder):
            flt_neworder = tree.shapeKeyTreeOrder # This can be used to present the keys
        else:
            print("Items are missing in tree. Shape key tree and shape key list are not the same length")

        def filter_set(i, isVisible):
            # self.bitflag_filter_item allows a shape key to be shown.
            # 0 will prevent a shape key from being shown.
            
            flt_flags[i] = self.bitflag_filter_item if isVisible else 0
        
        def filter_get(i):
            
            return flt_flags[i] != 0
            
        

        renewSearch=False
        name_filters = [False] * len(key_blocks)

        if self.filter_name:
            filtering_by_name = True

            if tree.previousSearch!=self.filter_name or tree.previousItenCount!=len(key_blocks):
                tree.buffered_flt_flags=[]
                tree.previousSearch=self.filter_name
                tree.previousItenCount=len(key_blocks)
                renewSearch=True

                print("Renew search")
            
            if renewSearch:
                # This is expensive each draw cycle, so we use buffer
                flt_flags = helper_funcs.filter_items_by_name(
                    self.filter_name,
                    self.bitflag_filter_item, key_blocks, 'name')
                
            else:
                flt_flags=tree.buffered_flt_flags
                name_filters=tree.buffered_name_filters

                if len(flt_flags)<len(key_blocks):
                    flt_flags = [self.bitflag_filter_item] * len(key_blocks)

            for i in range(len(flt_flags)):
                if flt_flags[i] == self.bitflag_filter_item:
                    name_filters[i] = True
        else:
            # Initialize every shape key as visible.
            flt_flags = [self.bitflag_filter_item] * len(key_blocks)


        filtering_by_name=False
        for idx, shapeKey in enumerate(key_blocks):     
            
            node=tree.getNodeByName(shapeKey.name)

            if not node:
                continue

            nodeHasParents=node.hasParents()
            
            if nodeHasParents and node.parentIsClosed() and not filtering_by_name:
                filter_set(idx, isVisible=False) # Hide item
            
            if filtering_by_name and nodeHasParents and renewSearch:
                # This is expensive each draw cycle, so we skip if we can and rely on buffer
                parents=node.getAncestryNames()
                for p in parents:
                    parent_index = key_blocks.find(p)
                    parent_hidden = not name_filters[parent_index]
                    
                    if name_filters[idx] and parent_hidden:
                        filter_set(parent_index, True) # Show item
            
            # if core.settings.show_filtered_folder_contents:

            #     # if node.hasChildren() and node.isOpen():
            #     #     # for i in range(len(node.children)):
            #     #     # filter_set(idx + 1 + i, True)
            
            if core.settings.shape_key_limit_to_favorites:
                if not node.isPartOfFavorites(bookmarkedShapeKeys):
                   filter_set(idx, isVisible=False) 

            if core.settings.shape_key_limit_to_active:
                if node.hasChildren():
                    filter_set(idx, isVisible=False)
                else:
                    val = core.settings.filter_active_threshold
                    below = core.settings.filter_active_below
                    
                    in_active_range = \
                        shapeKey.value <= val if \
                        below else \
                        shapeKey.value >= val
                    
                    filter_set(idx, in_active_range)
            
            if core.settings.show_selected:
                if node.hasChildren():
                    filter_set(idx, isVisible=False)
                else:
                    
                    
                    is_selected = tree.keyIsSelected(shapeKey.name)
                    
                    filter_set(idx, is_selected)
        
        tree.buffered_flt_flags=flt_flags
        tree.buffered_name_filters=name_filters

        return flt_flags, flt_neworder

class PK_MESH_UL_shape_keys_tools(PK_MESH_shape_keys_tools,bpy.types.UIList):
    minimized=False

class PK_MESH_UL_shape_keys_tools_minimized(PK_MESH_shape_keys_tools,bpy.types.UIList):
    tree_name=TREE_SK_TRANSFER_NAME
    minimized=True




def draw_shapekey_list_box(layout, activeObj, active_key, selections,minimized=False):
    ######################
    ######## LIST ########
    ######################
    # def draw_item(self, context, layout, data, item, icon, active_data, active_propname):
    # TODO: make shape_keys contain sorted keys from our tree
    row = layout.row()

    
    core.settings = bpy.context.scene.shape_keys_tools
    if not core.settings:
        row.label(text="Core.settings None: not properly registered")
        return

    listtype_name="PK_MESH_UL_shape_keys_tools"
    if minimized: listtype_name="PK_MESH_UL_shape_keys_tools_minimized"

    ensure_shapekeys(activeObj)

    if memory.tree and activeObj.data.shape_keys:

        op=row.template_list(
            listtype_name=listtype_name,
            dataptr=activeObj.data.shape_keys,
            propname="key_blocks",
            active_dataptr=activeObj,
            active_propname='active_shape_key_index',
            list_id='shape_keys_tools',
            rows=8 )

    col = row.column(align=True)
    
    if not minimized:
        #####################
        ######## ADD ########
        #####################
        
        row = col.row(align=True)
        
        if selections:
            row.menu(
                menu='MESH_MT_skp_shape_key_add_context_menu',
                icon='ADD',
                text="")
        
        else:
            op = row.operator_menu_hold(
                operator='object.skp_shape_key_add',
                icon='ADD',
                text="",
                menu='MESH_MT_skp_shape_key_add_context_menu')
            
            op.type = 'DEFAULT'
        
        ######################
        ######## COPY ########
        ######################
        
        row = col.row(align=True)
        
        if selections:
            row.menu(
                menu='MESH_MT_skp_shape_key_copy_context_menu',
                icon='PASTEDOWN',
                text="")
        else:
            op = row.operator_menu_hold(
                operator='object.skp_shape_key_copy',
                icon='PASTEDOWN',
                text="",
                menu='MESH_MT_skp_shape_key_copy_context_menu')
            
            op.mirror = 0
            op.select = False
            op.custom = False
        
        ########################
        ######## REMOVE ########
        ########################
        
        row = col.row(align=True)
        
        if selections:
            row.menu(
                menu='MESH_MT_skp_shape_key_remove_context_menu',
                icon='REMOVE',
                text="")
        else:
            op = row.operator_menu_hold(
                operator='object.skp_shape_key_remove',
                icon='REMOVE',
                text="",
                menu='MESH_MT_skp_shape_key_remove_context_menu')
            
            op.type = 'DEFAULT'
        
        #######################
        ######## OTHER ########
        #######################
        
        if not active_key:
            return
        
        activeNode=memory.tree.getNodeByName(active_key.name)

        col.separator()
        if selections:
            op = col.operator(
                operator='object.shape_key_deselect_all',
                text="",
                translate=False,
                depress=True,
                icon='CHECKBOX_HLT')
            op.mode = 'NONE'
            op.active_object_name=tree.get_active_object().name

        
        if tree.backup_is_old():
            row = col
            row.operator(
                operator='wm.sk_savestru',
                text="",
                depress=True,
                icon='FILE_TICK')

        row = col
        row.menu(
            menu='MESH_MT_skp_shape_key_other_context_menu_folders',
            icon='FILE_FOLDER',
            text="")  
        row.menu(
            menu='MESH_MT_skp_shape_key_other_context_menu',
            icon='DOWNARROW_HLT',
            text="")



        if not active_key:
            return
        
        col.separator()
        
        # loc = memory.tree.get_location(active_key.name)
        
        sub = col.column(align=True)
        row = sub.row(align=True)
        row.enabled = bool(selections) or (not activeNode.isFirst)
        op = row.operator(
            operator='object.skp_shape_key_move',
            icon='TRIA_UP_BAR',
            text="")
        
        op.type = 'TOP'
        op.selected = bool(selections)
        
        op = sub.operator(
            operator='object.skp_shape_key_move',
            icon='TRIA_UP',
            text="")
        
        op.type = 'UP'
        op.selected = bool(selections)
        row.enabled = bool(selections) or (not activeNode.isLast)
        
        op = sub.operator(
            operator='object.skp_shape_key_move',
            icon='TRIA_DOWN',
            text="")
        
        op.type = 'DOWN'
        op.selected = bool(selections)
        
        row = sub.row(align=True)
        row.enabled = bool(selections) or (not activeNode.isLast)
        op = row.operator(
            operator='object.skp_shape_key_move',
            icon='TRIA_DOWN_BAR',
            text="")
        
        op.type = 'BOTTOM'
        op.selected = bool(selections)
    else:
        row = col.row()
        op=row.menu(
            menu='MESH_MT_skp_shape_key_other_context_menu_select',
            icon='DOWNARROW_HLT',
            text="")
    