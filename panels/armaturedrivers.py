import bpy
from bpy.props import StringProperty, IntProperty, FloatProperty, BoolProperty, CollectionProperty
from ..utils.class_registration_functions import *
from ..utils import *

def get_armayture(obj):
    
    if not obj:
        return None

    if obj.type=="ARMATURE":
        return obj

    if obj.parent and obj.parent.type=="ARMATURE":
        return obj.parent # Armature

    return None

# -------------------------------------------------------------------
# 1. Data Model for the Custom Property List
# -------------------------------------------------------------------
class CustomPropertyItem(bpy.types.PropertyGroup):
    """Data container representing a property snapshot in the UIList"""
    prop_name: StringProperty(name="Property Name")
    prop_value_str: StringProperty(name="Value String")
    prop_value_num: FloatProperty(name="Numeric Value", default=0.0)
    is_numeric: BoolProperty(name="Is Numeric", default=False)
    source_type: StringProperty(name="Source", default="Object") # Tracks "Object" or "Data/Armature"

# -------------------------------------------------------------------
# 2. UI List with Integrated Text & Numeric Filters
# -------------------------------------------------------------------
class MESH_UL_custom_props(bpy.types.UIList):
    """Custom UIList handling text partial search and numeric value filtering"""
    
    def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        split = layout.split(factor=0.6)
        
        # Display source icon to quickly distinguish Object vs Armature data properties
        src_icon = 'ARMATURE_DATA' if item.source_type == "Armature" else 'OBJECT_DATA'
        
        row_left = split.row()
        row_left.label(text=item.prop_name, icon=src_icon)
        
        split.label(text=item.prop_value_str)

    def draw_filter(self, context,layout):
        
        # Top row: Native text filter and sorting layout
        row = layout.row(align=True)
        row.prop(self, "filter_name", text="", icon='VIEWZOOM')
        row.prop(self, "use_filter_sort_alpha", text="", icon='SORTALPHA')
        if self.use_filter_sort_alpha:
            row.prop(self, "use_filter_sort_reverse", text="", icon='SORT_DESC')

        # Additional Tray Row: Numeric boundary filtering inputs
        scene = context.scene
        box = layout.box()
        box.label(text="Filter by Numeric Value Range:", icon='FILTER')
        
        row_num = box.row(align=True)
        row_num.prop(scene, "prop_filter_use_num", text="Enable Range")
        
        # Disable sub-inputs if numeric filtering is switched off
        sub_row = row_num.row(align=True)
        sub_row.active = scene.prop_filter_use_num
        sub_row.prop(scene, "prop_filter_min", text="Min")
        sub_row.prop(scene, "prop_filter_max", text="Max")

    def filter_items(self, context, data, propname):
        items = getattr(data, propname)
        scene = context.scene
        
        flt_flags = [self.bitflag_filter_item] * len(items)
        flt_neworder = []
        
        for idx, item in enumerate(items):
            # 1. Partial Name Text Filtering (Case-Insensitive)
            if self.filter_name:
                if self.filter_name.lower() not in item.prop_name.lower():
                    flt_flags[idx] &= ~self.bitflag_filter_item
                    continue
            
            # 2. Numeric Boundaries Filtering
            if scene.prop_filter_use_num:
                if not item.is_numeric:
                    flt_flags[idx] &= ~self.bitflag_filter_item
                else:
                    val = item.prop_value_num
                    if val < scene.prop_filter_min or val > scene.prop_filter_max:
                        flt_flags[idx] &= ~self.bitflag_filter_item
                        
        # 3. Alphabetical Sort Mapping 
        if self.use_filter_sort_alpha:
            sort_data = [(idx, item.prop_name) for idx, item in enumerate(items)]
            sort_data.sort(key=lambda x: x[1], reverse=self.use_filter_sort_reverse)
            flt_neworder = [idx for idx, _ in sort_data]
            
        return flt_flags, flt_neworder

def on_list_item_clicked(self, context):
    
    obj = get_armayture(context.active_object)

    if not obj or len(obj.my_custom_props_list) == 0:
        return {'CANCELED'}

    idx = obj.my_custom_props_index
    
    
    if idx >= 0 and idx < len(obj.my_custom_props_list):
        target_item = obj.my_custom_props_list[idx]
        prop_to_del = target_item.prop_name
        
        context.scene.prop_rename_input_str=prop_to_del
    
    # --- YOUR CLICK ACTION GOES HERE ---
    # print(f"User clicked list item index: {clicked_idx} (Name: {clicked_item_name})")
        
    # Safe closure to update other UI properties (like a rename input field)
    def deferred_click_response():
        if bpy.context and bpy.context.scene:
            # Update text field safely without throwing "Writing to ID class not allowed"
            bpy.context.scene.prop_rename_input_str = prop_to_del
        return None # Runs exactly once

    bpy.app.timers.register(deferred_click_response)
    
# -------------------------------------------------------------------
# 3. Operations (Data Syncing & Parsing)
# -------------------------------------------------------------------
class OBJECT_OT_refresh_custom_props(bpy.types.Operator):
    """Scan the active object and its armature data block for properties"""
    bl_idname = "object.refresh_custom_props"
    bl_label = "Refresh Properties"
    bl_options = {'INTERNAL'}


    
    def execute(self, context):

        if not refresh_armature_driver_list(context):
            return {'CANCELED'}

        return {'FINISHED'}
            
        
def refresh_armature_driver_list(context):
        obj = get_armayture(context.active_object)
        if not obj:
            return False
       
        obj.my_custom_props_list.clear()
        ignore_props = ['_RNA_UI', 'cycles']
        # Helper function to append properties to our custom collection view list
        def add_properties(data_block, source_label):
            for prop_key in data_block.keys():
                if prop_key not in ignore_props:
                    item = obj.my_custom_props_list.add()
                    item.prop_name = prop_key
                    item.source_type = source_label
                    raw_val = data_block[prop_key]
                    item.prop_value_str = str(raw_val)
                    
                    if isinstance(raw_val, (int, float)):
                        item.prop_value_num = float(raw_val)
                        item.is_numeric = True
                    else:
                        item.is_numeric = False

        # 1. Grab Object levels custom properties
        # add_properties(obj, "Object")
        
        # 2. Grab Armature levels custom properties if applicable
        if obj.type == 'ARMATURE' and obj.data:
            add_properties(obj.data, "Armature")
                    
        return True

class OBJECT_OT_delete_custom_prop(bpy.types.Operator):
    """Delete selected property track from either Object or Armature data block"""
    bl_idname = "object.delete_custom_prop"
    bl_label = "Delete Property"
    bl_options = {'UNDO'}

    
    def execute(self, context):
        obj = get_armayture(context.active_object)

        if not obj:
            return {'CANCELED'}

        idx = obj.my_custom_props_index
           
        
        if idx >= 0 and idx < len(obj.my_custom_props_list):
            target_item = obj.my_custom_props_list[idx]
            prop_to_del = target_item.prop_name
                
            
            # Determine correct deletion target block based on recorded source string
            if target_item.source_type == "Armature" and obj.type == 'ARMATURE' and obj.data:
                if prop_to_del in obj.data:
                    del obj.data[prop_to_del]
            else:
                if prop_to_del in obj:
                    del obj[prop_to_del]
                
            bpy.ops.object.refresh_custom_props()
            obj.my_custom_props_index = max(0, idx - 1)
            
        return {'FINISHED'}

class OBJECT_OT_update_driver_expression(bpy.types.Operator):
    """Apply edited expression string back to actual property driver"""
    bl_idname = "object.update_driver_expression"
    bl_label = "Update Driver"
    bl_options = {'UNDO'}
    
    expr_input: StringProperty(name="New Expression")
    
    def execute(self, context):
        obj = get_armayture(context.active_object)

        if not obj:
            return {'CANCELED'}


        idx = obj.my_custom_props_index
        item = obj.my_custom_props_list[idx]
        
        # Point to the target data block
        data_block = obj.data if (item.source_type == "Armature" and obj.type == 'ARMATURE') else obj
        target_path = f'["{item.prop_name}"]'
        
        if data_block.animation_data:
            for fcurve in data_block.animation_data.drivers:
                if fcurve.data_path == target_path:
                    fcurve.driver.expression = self.expr_input
                    break
                    
        bpy.ops.object.refresh_custom_props()
        return {'FINISHED'}



class OBJECT_OT_copy_property_and_driver(bpy.types.Operator):
    """Apply edited expression string back to actual property driver"""
    bl_idname = "object.copy_proprty_driver"
    bl_label = "Copy property"
    bl_options = {'UNDO'}
    
    def execute(self, context):
        obj = get_armayture(context.active_object)

        if not obj:
            return {'CANCELED'}

        idx = obj.my_custom_props_index

        print("Copy start")
        
        if idx >= 0 and idx < len(obj.my_custom_props_list):
            target_item = obj.my_custom_props_list[idx]
            source_prop_name = target_item.prop_name
            
            print("Copy {source_prop_name}")
            
            # Determine correct deletion target block based on recorded source string
            duplicate_custom_property_with_driver(obj, source_prop_name, obj)
                
            bpy.ops.object.refresh_custom_props()
        return {'FINISHED'}



import re

def duplicate_custom_property_with_driver(source_obj, source_prop_name, target_obj, target_prop_name=None):
    """
    Copies a custom property and its exact driver setup. Automatically sweeps across 
    both Object-level and Armature-level data blocks dynamically, and automatically 
    appends a unique numbered suffix if the target property name already exists.
    
    :param source_obj: Object or Data block source target
    :param source_prop_name: Target source property string identifier
    :param target_obj: Destination Object or Data block target
    :param target_prop_name: Optional new custom property name. If None, auto-numbered.
    :return: True if successful, False otherwise
    """
    # 1. Armature Redirection Pass: Detect if property lives on object layer or armature data layer
    src_block = source_obj
    if isinstance(source_obj, bpy.types.Object) and source_obj.type == 'ARMATURE':
        if source_prop_name not in source_obj and source_obj.data and source_prop_name in source_obj.data:
            src_block = source_obj.data
            
    if source_prop_name not in src_block:
        print(f"Source property '{source_prop_name}' not found anywhere on selected input object.")
        return False
        
    # Determine the safest default target data block
    tar_block = target_obj
    if isinstance(target_obj, bpy.types.Object) and target_obj.type == 'ARMATURE':
        if src_block == getattr(source_obj, "data", None):
            tar_block = target_obj.data

    # 2. Handle Unique Naming and Auto-Numbering
    if target_prop_name is None:
        base_name = source_prop_name
        
        # If the base name doesn't exist yet on the target block, use it directly
        if base_name not in tar_block:
            target_prop_name = base_name
        else:
            # Check if the name already ends with a standard Blender pattern like _001, _002
            match = re.match(r"(.*?)(_(\d+))$", base_name)
            if match:
                base_name = match.group(1)
                count = int(match.group(3)) + 1
            else:
                count = 1
                
            # Loop and increment the numerical suffix until a unique slot is free
            target_prop_name = f"{base_name}_{count:03d}"
            while target_prop_name in tar_block:
                count += 1
                target_prop_name = f"{base_name}_{count:03d}"
    else:
        # If a explicit name was forced, do a basic check to prevent overlapping
        if target_prop_name in tar_block:
            print(f"Warning: Overwriting existing property '{target_prop_name}' on target.")

    # 3. Replicate Property data-block entries & custom panel limits (_RNA_UI mapping)
    tar_block[target_prop_name] = src_block[source_prop_name]
    
    if "_RNA_UI" in src_block and source_prop_name in src_block["_RNA_UI"]:
        if "_RNA_UI" not in tar_block:
            tar_block["_RNA_UI"] = {}
        tar_block["_RNA_UI"][target_prop_name] = src_block["_RNA_UI"][source_prop_name].to_dict()

    # 4. Dynamic Driver Scan
    source_path = f'["{source_prop_name}"]'
    if not (src_block.animation_data and src_block.animation_data.drivers):
        return True # Property copied, no animation dependencies found
        
    source_fcurve = src_block.animation_data.drivers.find(source_path)
    if not source_fcurve or not source_fcurve.driver:
        return True # Active driver isn't tracking this property
        
    source_driver = source_fcurve.driver

    # 5. Initialize clean Target animation channels
    target_path = f'["{target_prop_name}"]'
    if not tar_block.animation_data:
        tar_block.animation_data_create()
        
    existing_target_fcurve = tar_block.animation_data.drivers.find(target_path)
    if existing_target_fcurve:
        tar_block.animation_data.drivers.remove(existing_target_fcurve)
        
    target_fcurve = tar_block.animation_data.drivers.new(data_path=target_path)
    target_driver = target_fcurve.driver
    
    # Replicate driver operational settings
    target_driver.type = source_driver.type
    target_driver.expression = source_driver.expression
    
    # 6. Deep-copy Driver layout variables and target structures
    for src_var in source_driver.variables:
        tar_var = target_driver.variables.new()
        tar_var.name = src_var.name
        tar_var.type = src_var.type
        
        for idx, src_target in enumerate(src_var.targets):
            if idx >= len(tar_var.targets):
                break
                
            tar_target = tar_var.targets[idx]
            tar_target.id = src_target.id
            
            # Replicate custom target transformation tracking matrices
            if src_var.type == 'TRANSFORMS':
                tar_target.bone_target = src_target.bone_target
                tar_target.transform_type = src_target.transform_type
                tar_target.transform_space = src_target.transform_space
                
            elif src_var.type == 'SINGLE_PROP':
                tar_target.data_path = src_target.data_path
                
            elif src_var.type in {'ROTATION_DIFF', 'LOC_DIFF'}:
                pass # Target IDs handled by index loops

    # Refresh structural cache states cleanly
    if hasattr(tar_block, "id_data"):
        tar_block.id_data.update_tag()
        
    print(f"Successfully copied property to '{target_prop_name}'.")
    return True

# -------------------------------------------------------------------
# Helper Function: Separated Driver & Variable Layout Processing
# -------------------------------------------------------------------
def draw_driver_management_ui(layout, context, data_block, prop_name):
    """
    Renders the driver inspection, expression updater, variable list, 
    and adds options to inject or modify driver variables dynamically.
    """
    if not data_block.animation_data or not data_block.animation_data.drivers:
        layout.label(text="Driver Status: No active driver found", icon='DOT')
        return

    expected_path = f'["{prop_name}"]'
    driver_fcurve = data_block.animation_data.drivers.find(expected_path)

    if not driver_fcurve or not driver_fcurve.driver:
        layout.label(text="Driver Status: No active driver found", icon='DOT')
        return

    drv = driver_fcurve.driver
    layout.label(text=f"Driver Status: Active ({drv.type})", icon='DRIVER')
    layout.label(text="Expression:")
    # 1. Expression Update Sub-Section
    
    # Expose live tracking interface for updating fields safely
    col_drv = layout.split(factor=0.85, align=True)
    col_drv.prop(drv, "expression", text="")
    op_expr = col_drv.operator("object.update_driver_expression", text="Apply", icon='CHECKMARK')
    op_expr.expr_input = drv.expression
    
    layout.separator()
    
    # 2. Driver Variables Tracking Panel
    var_box = layout.box()
    row_header = var_box.row()
    row_header.label(text="Driver Variables:", icon='WORLD_DATA')
    
    # Quick action button to inject a new variable into the system
    op_add = row_header.operator("object.add_driver_variable", text="Add Variable", icon='ADD')
    op_add.prop_name = prop_name
    op_add.is_armature = (data_block.bl_rna.identifier == "Armature")

    if not drv.variables:
        var_box.label(text="No variables defined.", icon='INFO')
        return

    for v_idx, var in enumerate(drv.variables):
        row_var = var_box.row(align=True)
        row_var.prop(var, "name", text="")
        row_var.prop(var, "type", text="")
        
        # Action button to completely purge an individual variable track
        op_del = row_var.operator("object.delete_driver_variable", text="", icon='TRASH')
        op_del.prop_name = prop_name
        op_del.var_index = v_idx
        op_del.is_armature = (data_block.bl_rna.identifier == "Armature")
        
        # Display configurable sub-fields depending on variable configuration type
        for t_idx, target in enumerate(var.targets):
            target_box = var_box.box()
            target_box.prop(target, "id", text="Target Ob")
            
            if var.type == 'TRANSFORMS':
                if target.id and target.id.type == 'ARMATURE':
                    target_box.prop_search(target, "bone_target", target.id.data, "bones", text="Bone")
                target_box.prop(target, "transform_type", text="Type")
                target_box.prop(target, "transform_space", text="Space")
                
            elif var.type == 'SINGLE_PROP':
                target_box.prop(target, "data_path", text="Path")
                
            # Expose a structural save button per tracking block to ensure changes are synced safely
            op_save = target_box.operator("object.save_driver_variable", text="Save Variable Changes", icon='FILE_TICK')
            op_save.prop_name = prop_name
            op_save.var_index = v_idx
            op_save.target_index = t_idx
            op_save.is_armature = (data_block.bl_rna.identifier == "Armature")


# -------------------------------------------------------------------
# New Operators: Add, Delete, and Save Variable Layouts
# -------------------------------------------------------------------
class OBJECT_OT_add_driver_variable(bpy.types.Operator):
    """Inject a new variable slot into an active custom property driver path"""
    bl_idname = "object.add_driver_variable"
    bl_label = "Add Driver Variable"
    bl_options = {'UNDO'}

    prop_name: StringProperty()
    is_armature: bpy.props.BoolProperty()

    def execute(self, context):
        obj = get_armayture(context.active_object)

        data_block = obj.data if (self.is_armature and obj.type == 'ARMATURE') else obj
        
        expected_path = f'["{self.prop_name}"]'
        fcurve = data_block.animation_data.drivers.find(expected_path)
        
        if fcurve and fcurve.driver:
            new_var = fcurve.driver.variables.new()
            new_var.name = "var"  # Default fallback identifier name
            self.report({'INFO'}, f"Added new driver variable slot.")
            
        return {'FINISHED'}

class OBJECT_OT_delete_driver_variable(bpy.types.Operator):
    """Purge a variable allocation entirely from a structural driver tracker"""
    bl_idname = "object.delete_driver_variable"
    bl_label = "Delete Driver Variable"
    bl_options = {'UNDO'}

    prop_name: StringProperty()
    var_index: IntProperty()
    is_armature: bpy.props.BoolProperty()

    def execute(self, context):
        obj = get_armayture(context.active_object)

        data_block = obj.data if (self.is_armature and obj.type == 'ARMATURE') else obj
        
        expected_path = f'["{self.prop_name}"]'
        fcurve = data_block.animation_data.drivers.find(expected_path)
        
        if fcurve and fcurve.driver and len(fcurve.driver.variables) > self.var_index:
            var_to_remove = fcurve.driver.variables[self.var_index]
            fcurve.driver.variables.remove(var_to_remove)
            self.report({'INFO'}, "Removed driver variable.")
            
        return {'FINISHED'}

class OBJECT_OT_save_driver_variable(bpy.types.Operator):
    """Commit tracking alterations and push updates down to the graph evaluation queue"""
    bl_idname = "object.save_driver_variable"
    bl_label = "Save Driver Variable"
    bl_options = {'UNDO'}

    prop_name: StringProperty()
    var_index: IntProperty()
    target_index: IntProperty()
    is_armature: bpy.props.BoolProperty()

    def execute(self, context):
        obj = get_armayture(context.active_object)
        data_block = obj.data if (self.is_armature and obj.type == 'ARMATURE') else obj
        
        # Forcing evaluation graph synchronization tags
        if hasattr(data_block, "id_data"):
            data_block.id_data.update_tag()
            
        context.view_layer.update()
        self.report({'INFO'}, "Driver variable dependencies saved and compiled successfully.")
        return {'FINISHED'}

class OBJECT_OT_rename_custom_prop(bpy.types.Operator):
    """Rename a custom property key and seamlessly safe-migrate attached animation paths"""
    bl_idname = "object.rename_custom_prop"
    bl_label = "Rename Property"
    bl_options = {'UNDO'}

    new_name: StringProperty(name="New Name")
    source_type: StringProperty()
    old_name: StringProperty()

    def execute(self, context):
        obj = get_armayture(context.active_object)
        if not self.new_name or self.new_name == self.old_name:
            return {'CANCELED'}

        # Verify renaming constraints against valid naming standards
        clean_name = self.new_name #bpy.path.clean_name(self.new_name)
        
        is_armature = (self.source_type == "Armature" and obj.type == 'ARMATURE' and obj.data)
        data_block = obj.data if is_armature else obj

        if clean_name in data_block:
            self.report({'ERROR'}, f"Property name '{clean_name}' already exists on target block!")
            return {'CANCELED'}

        # 1. Migrate values and property configurations (_RNA_UI)
        data_block[clean_name] = data_block[self.old_name]
        
        if "_RNA_UI" in data_block and self.old_name in data_block["_RNA_UI"]:
            data_block["_RNA_UI"][clean_name] = data_block["_RNA_UI"][self.old_name].to_dict()
            del data_block["_RNA_UI"][self.old_name]

        del data_block[self.old_name]

        # 2. Update Driver paths targeting this specific renamed value key
        if data_block.animation_data and data_block.animation_data.drivers:
            old_path = f'["{self.old_name}"]'
            new_path = f'["{clean_name}"]'
            fcurve = data_block.animation_data.drivers.find(old_path)
            if fcurve:
                fcurve.data_path = new_path

        # Recompile graph dependencies
        if hasattr(data_block, "id_data"):
            data_block.id_data.update_tag()
        
        bpy.ops.object.refresh_custom_props()
        self.report({'INFO'}, f"Renamed '{self.old_name}' to '{clean_name}' successfully.")
        return {'FINISHED'}



# -------------------------------------------------------------------
# 4. Interface Panel Layout
# -------------------------------------------------------------------
class VIEW3D_PT_custom_props_manager(bpy.types.Panel):
    """N-Panel Wrapper UI"""
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'data'
    bl_label = "Armature drivers"
    bl_idname = "VIEW3D_PT_custom_props_manager"

    def draw_header(self, context):
        # This draws the icon in the header
        self.layout.label(text="", icon='ARMATURE_DATA')

    @classmethod
    def poll(cls, context):
        obj = get_armayture(context.active_object)
       
        return False and obj != None
    
    def draw(self, context):
        layout = self.layout

        refresh_armature_driver_list(context)

        draw_armature_drivers(layout, context)

def draw_armature_drivers(layout, context):
        scene = context.scene
        armature = get_armayture(context.active_object)
        
        if not armature:
            layout.label(text="Select an object", icon='OBJECT_DATA')
            return
            
        layout.label(text=f"{armature.name}", icon='ARMATURE_DATA')
        layout.operator("object.refresh_custom_props", icon='FILE_REFRESH')
        layout.separator()
        
        # 1. Main View Window UIList
        row = layout.row()
        row.template_list(
            "MESH_UL_custom_props", 
            "MESH_UL_custom_props", 
            armature, "my_custom_props_list", 
            armature, "my_custom_props_index",
            ##type_modifier="MESH_UL_custom_props"
        )
        
        layout.separator()

        # 2. Context Editing Fields for Highlighted Selection
        idx = armature.my_custom_props_index
        
        if idx >= 0 and idx < len(armature.my_custom_props_list):
            item = armature.my_custom_props_list[idx]
        
            src_icon = 'ARMATURE_DATA' if item.source_type == "Armature" else 'OBJECT_DATA'
            
            box = layout.box()
            box.label(text=f"Selected:", icon=src_icon)
            
            
            # Determine the exact target data block where the custom property resides
            is_armature = (item.source_type == "Armature" and armature.type == 'ARMATURE' and armature.data)
            data_block = armature.data if is_armature else armature
            
            # Integrated Inline Renaming Row
            row_rename = box.split(factor=0.85, align=True)
            row_rename.prop(scene, "prop_rename_input_str", text="")
            op_ren = row_rename.operator("object.rename_custom_prop", text="Rename")
            op_ren.new_name = scene.prop_rename_input_str 
            op_ren.old_name = item.prop_name
            op_ren.source_type = item.source_type
            
            #layout.operator("object.delete_custom_prop", text="Delete operator", icon='TRASH', text="")
            box.operator("object.copy_proprty_driver", text="Copy operator and its drivers", icon='DUPLICATE')
        
            
            # Forward formatting operations straight to our newly decoupled layout code
            draw_driver_management_ui(box, context, data_block, item.prop_name)
            


# -------------------------------------------------------------------
# 5. Registration
# -------------------------------------------------------------------
classes = (
    CustomPropertyItem,
    MESH_UL_custom_props,
    OBJECT_OT_refresh_custom_props,
    OBJECT_OT_delete_custom_prop,
    VIEW3D_PT_custom_props_manager,
    OBJECT_OT_update_driver_expression,
    OBJECT_OT_copy_property_and_driver,
    OBJECT_OT_add_driver_variable,
    OBJECT_OT_delete_driver_variable,
    OBJECT_OT_save_driver_variable,
    OBJECT_OT_rename_custom_prop,
)


def registerArmatureDriverPanel():
    for cls in classes:
        register_class(cls)

    # These are local.
    bpy.types.Object.my_custom_props_list = CollectionProperty(type=CustomPropertyItem)
    bpy.types.Object.my_custom_props_index = IntProperty(name="Selected Property Index", default=0, update=on_list_item_clicked )
    
    bpy.types.Scene.prop_filter_use_num = BoolProperty(name="Use Range", default=False)
    bpy.types.Scene.prop_filter_min = FloatProperty(name="Min Boundary", default=0.0)
    bpy.types.Scene.prop_filter_max = FloatProperty(name="Max Boundary", default=100.0)
    bpy.types.Scene.prop_rename_input_str = StringProperty(name="Rename Target")

def unRegisterArmatureDriverPanel(): 
    for cls in reversed(classes):
        unregister_class(cls)

    # These are local.     
    del bpy.types.Object.my_custom_props_list
    del bpy.types.Object.my_custom_props_index
    del bpy.types.Scene.prop_filter_use_num
    del bpy.types.Scene.prop_filter_min
    del bpy.types.Scene.prop_filter_max
    del bpy.types.Scene.prop_rename_input_str
