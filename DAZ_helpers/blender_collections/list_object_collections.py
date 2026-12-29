import bpy  # type: ignore
from bpy.props import (  # type: ignore
    BoolProperty,
    CollectionProperty,
    EnumProperty,
    IntProperty,
    PointerProperty,
    StringProperty,
)
from bpy.types import Operator, Panel, PropertyGroup, UIList  # type: ignore

from ...system.utils.blender_collection_functions import get_selected_item_parent_collection  # type: ignore
from ..utils.selected_object_functions import get_selected_mesh  # type: ignore

# Guard flag to prevent infinite loops between List -> Viewport and Viewport -> List
_is_syncing_selection = False
_msgbus_owner = object()

_selected_object=None


# -------------------------------------------------------------------
# 1. Data Structures
# -------------------------------------------------------------------
class COLLECTIONTREE_PG_item(PropertyGroup):
    item_type: EnumProperty(
        items=[
            ("COLLECTION", "Collection", ""),
            ("OBJECT", "Object", ""),
        ],
        default="COLLECTION",
    ) # type: ignore
    collection: PointerProperty(
        name="Collection",
        type=bpy.types.Collection,
    ) # type: ignore
    obj: PointerProperty(
        name="Object",
        type=bpy.types.Object,
    ) # type: ignore
    depth: IntProperty(
        name="Depth",
        default=0,
    ) # type: ignore
    has_children: BoolProperty(
        name="Has Children",
        default=False,
    ) # type: ignore
    is_enabled:BoolProperty(
        name="Is enabled",
        default=True,
    ) # type: ignore


def on_active_index_changed(self, context: bpy.types.Context) -> None:
    """1. List -> Viewport: Select object in the viewport when selected in the UIList."""
    global _is_syncing_selection
    if _is_syncing_selection:
        return

    if self.active_index < 0 or self.active_index >= len(self.items):
        return

    item = self.items[self.active_index]
    if item.item_type != "OBJECT" or not item.obj:
        return

    obj = item.obj
    # Ensure object is in the current view layer and selectable
    if obj.name not in context.view_layer.objects:
        return

    _is_syncing_selection = True
    try:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        context.view_layer.objects.active = obj
    finally:
        _is_syncing_selection = False


class COLLECTIONTREE_PG_state(PropertyGroup):
    root_collection: PointerProperty(
        name="Root Collection",
        type=bpy.types.Collection,
        description="Root collection whose sub-collections and objects will be displayed",
        update=lambda self, context: rebuild_collection_tree(context),
    ) # type: ignore
    items: CollectionProperty(
        type=COLLECTIONTREE_PG_item,
    ) # type: ignore
    active_index: IntProperty(
        name="Active Index",
        default=0,
        update=on_active_index_changed,
    ) # type: ignore


# -------------------------------------------------------------------
# 2. Tree Flattening & Viewport -> List Sync
# -------------------------------------------------------------------
def rebuild_collection_tree(context: bpy.types.Context) -> None:
    """Flatten sub-collections and objects under `root_collection` into `items`."""
    state = context.scene.collection_tree_state
    state.items.clear()

    root = get_selected_item_parent_collection() # state.root_collection or context.scene.collection
    if not root:
        return

    def traverse(parent_col: bpy.types.Collection, depth: int,parent_is_enabled=True) -> None:
        # 1. Add child collections first
        for child_col in parent_col.children:
            col_item = state.items.add()
            col_item.item_type = "COLLECTION"
            col_item.collection = child_col
            col_item.depth = depth
            col_item.has_children = (len(child_col.children) + len(child_col.objects)) > 0    
            col_item.is_enabled=parent_is_enabled

            is_enabled=parent_is_enabled and not child_col.hide_viewport

            if col_item.has_children and child_col.get("_ui_expanded", True):
                traverse(child_col, depth + 1,is_enabled)

        # 2. Add objects belonging directly to this collection
        for obj in parent_col.objects:
            if obj.name.startswith("IK"):
                obj_item = state.items.add()
                obj_item.item_type = "OBJECT"
                obj_item.obj = obj
                obj_item.depth = depth
                obj_item.has_children = False
                obj_item.is_enabled=parent_is_enabled

    traverse(root, depth=0)


def expand_ancestors_for_object(
    root: bpy.types.Collection, target_obj: bpy.types.Object
) -> bool:
    """Expand any collapsed parent collections containing `target_obj`."""
    if target_obj.name in root.objects:
        return True

    for child_col in root.children:
        if expand_ancestors_for_object(child_col, target_obj):
            child_col["_ui_expanded"] = True
            return True

    return False


def on_viewport_active_object_changed() -> None:
    """2. Viewport -> List: Highlight the active viewport object in the UIList."""
    global _is_syncing_selection
    if _is_syncing_selection:
        return

    context = bpy.context
    if not context or not hasattr(context.scene, "collection_tree_state"):
        return

    active_obj = context.view_layer.objects.active
    if not active_obj:
        return

    state = context.scene.collection_tree_state
    root = state.root_collection or context.scene.collection

    # Expand collapsed collections if needed so the object row exists in `state.items`
    if expand_ancestors_for_object(root, active_obj):
        rebuild_collection_tree(context)

    for idx, item in enumerate(state.items):
        if item.item_type == "OBJECT" and item.obj == active_obj:
            if state.active_index != idx:
                _is_syncing_selection = True
                try:
                    state.active_index = idx
                finally:
                    _is_syncing_selection = False
            break

    # Redraw UI regions so the highlight updates immediately
    for window in context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


# -------------------------------------------------------------------
# 3. Operators (Refresh & Expand/Collapse)
# -------------------------------------------------------------------
class COLLECTIONTREE_OT_refresh(Operator):
    bl_idname = "collection_tree.refresh"
    bl_label = "Refresh Collection Tree"
    bl_description = "Rebuild the nested collection and object list"

    def execute(self, context):
        rebuild_collection_tree(context)
        return {"FINISHED"}


class COLLECTIONTREE_OT_toggle_expand(Operator):
    bl_idname = "collection_tree.toggle_expand"
    bl_label = "Expand/Collapse Collection"
    bl_options = {"INTERNAL"}

    collection_name: StringProperty()
    index: bpy.props.IntProperty()

    def execute(self, context):
        col = bpy.data.collections.get(self.collection_name)

        state = context.scene.collection_tree_state
        state.active_index=self.index

        if col:
            col["_ui_expanded"] = not col.get("_ui_expanded", True)
            rebuild_collection_tree(context)
        return {"FINISHED"}



def is_collection_enabled(collection_name, view_layer=None):
    """
    Checks if a collection is enabled (not excluded) in the specified view layer.
    
    :param collection_name: Name of the collection (str)
    :param view_layer: ViewLayer object (defaults to context.view_layer)
    :return: True if enabled, False if excluded or not found
    """
    if view_layer is None:
        view_layer = bpy.context.view_layer
    
    # Recursively find the LayerCollection matching the collection name
    def find_layer_collection(layer_coll, name):
        if layer_coll.name == name:
            return layer_coll
        for child in layer_coll.children:
            found = find_layer_collection(child, name)
            if found:
                return found
        return None
    
    layer_coll = find_layer_collection(view_layer.layer_collection, collection_name)
    
    if layer_coll is None:
        return False  # Collection not found in this view layer
    
    # exclude=True means it's unchecked/disabled
    return not layer_coll.exclude
# -------------------------------------------------------------------
# 4. UIList
# -------------------------------------------------------------------
def get_object_icon(obj: bpy.types.Object) -> str:
    icon_map = {
        "MESH": "OUTLINER_OB_MESH",
        "ARMATURE": "OUTLINER_OB_ARMATURE",
        "EMPTY": "OUTLINER_OB_EMPTY",
        "CURVE": "OUTLINER_OB_CURVE",
        "CAMERA": "OUTLINER_OB_CAMERA",
        "LIGHT": "OUTLINER_OB_LIGHT",
        "LATTICE": "OUTLINER_OB_LATTICE",
        "FONT": "OUTLINER_OB_FONT",
    }
    return icon_map.get(obj.type, "OBJECT_DATA")

disable_content=False
disble_startlevel=0
class COLLECTIONTREE_UL_list(UIList):
    bl_idname = "COLLECTIONTREE_UL_list"
    


    def draw_item(
        self,
        context,
        layout,
        data,
        item,
        icon,
        active_data,
        active_propname,
        index,
    ):
        row = layout.row(align=True)
        
        global disable_content
        global disble_startlevel
        # Indentation based on hierarchy depth
        if item.depth > 0:
            indent = row.row(align=True)
            if item.item_type == "COLLECTION":
                indent.ui_units_x = item.depth * .5
            else:
                indent.ui_units_x = (item.depth+1) * .5
            indent.label(text="")
        
        is_enabled=item.is_enabled

        if item.item_type == "COLLECTION":
            col = item.collection
            if not col:
                return
            
            if item.has_children:
                is_expanded = col.get("_ui_expanded", True)
                arrow_icon = "DOWNARROW_HLT" if is_expanded else "RIGHTARROW"
                op = row.operator(
                    "collection_tree.toggle_expand",
                    text="",
                    icon=arrow_icon,
                    emboss=False,
                )
                op.collection_name = col.name
                op.index = index
            else:
                spacer = row.row(align=True)
                spacer.label(text="", icon="RIGHTARROW")
                spacer.enabled=False

            display_name=col.name.split(".")[0]
            row.label(text=display_name, icon="OUTLINER_COLLECTION")

            spacer = row.row(align=True)
            spacer.label(text="")
            
            # mute_icon = "HIDE_ON" if col.hide_viewport else "HIDE_OFF"
            # mute_icon = "HIDE_ON"
            buttons = layout.row(align=True)
            buttons.alignment = 'RIGHT'
            buttons.use_property_decorate = False
            buttons.prop(col, "hide_viewport", text="", emboss=False)
            buttons.enabled=is_enabled
            
        elif item.item_type == "OBJECT":
            obj = item.obj
            if not obj:
                return
            
            row.enabled=is_enabled

            # spacer = row.row(align=True)
            # spacer.ui_units_x = 0.85
            # spacer.label(text="", icon="BLANK1")
            display_parts=obj.name.split(".")
            
            display_name=obj.name
            if len(display_parts)>1:
                display_name=display_parts[1]
            
    
            row.label(text=display_name, icon="ORIENTATION_LOCAL")

            buttons = layout.row(align=True)
            buttons.alignment = 'RIGHT'
            if not is_enabled:
                buttons.label(text="", icon="HIDE_ON")
            else:
                buttons.label(text="", icon="HIDE_OFF")
# -------------------------------------------------------------------
# 5. Panel
# -------------------------------------------------------------------
class COLLECTIONTREE_PT_panel(Panel):
    bl_label = "Collection Tree"
    bl_idname = "COLLECTIONTREE_PT_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Tool"

    def draw(self, context):
        layout = self.layout
        state = context.scene.collection_tree_state

        row = layout.row(align=True)
        row.prop(state, "root_collection", text="")
        row.operator("collection_tree.refresh", text="", icon="FILE_REFRESH")

        layout.template_list(
            "COLLECTIONTREE_UL_list",
            "",
            state,
            "items",
            state,
            "active_index",
            rows=12,
        )

def draw_collenction_tree(context,layout):
    global _selected_object
    state = context.scene.collection_tree_state

    #if _selected_object!=getSourceMesh():
    bpy.app.timers.register(lambda c=context:rebuild_collection_tree(c), first_interval=0.5)

    _selected_object=get_selected_mesh()

    layout.template_list(
        "COLLECTIONTREE_UL_list",
        "",
        state,
        "items",
        state,
        "active_index",
        rows=12,
    )    
# -------------------------------------------------------------------
# 6. Registration & MessageBus Subscription
# -------------------------------------------------------------------

classes = (
    COLLECTIONTREE_PG_item,
    COLLECTIONTREE_PG_state,
    COLLECTIONTREE_OT_refresh,
    COLLECTIONTREE_OT_toggle_expand,
    COLLECTIONTREE_UL_list,
    COLLECTIONTREE_PT_panel,
)

def register_msgbus():
    bpy.msgbus.subscribe_rna(
        key=(bpy.types.LayerObjects, "active"),
        owner=_msgbus_owner,
        args=(),
        notify=on_viewport_active_object_changed,
    )
def register_collection_browser():
    for cls in classes:
        bpy.utils.register_class(cls)
    
    bpy.types.Scene.collection_tree_state = PointerProperty(type=COLLECTIONTREE_PG_state)
    register_msgbus()
    
def unregister_collection_browser():
    bpy.msgbus.clear_by_owner(_msgbus_owner)
    del bpy.types.Scene.collection_tree_state
    
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
        
