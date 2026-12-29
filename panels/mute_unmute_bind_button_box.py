
import bpy

from ..DAZ_helpers.shapekeys.utils_shapekey_copy import *
from ..memory import TREE_STORE_NAME
from ..utils import *
from ..utils.class_registration_functions import *

# Define the names of the armature and the object with drivers
PK_SK_STORE="pk_shapeKeySettings"
PK_SK_STORE_TOGGLE="pk_shapeKeySettings_toggle"

def attachShapeKeysToParentArmature():
    
    obj = bpy.context.active_object
    armature =obj.parent

    if not obj.data: return
    if not obj.type=='MESH': return
    if not armature.type=="ARMATURE": return

    print("Link mesh to armature")

    shape_keys=obj.data.shape_keys


    if shape_keys:
        drivers = shape_keys.animation_data.drivers.items()
        
        for drv in drivers:
            drvIt2= drv[1]
            drvDrv = drvIt2.driver
            drvVars = drvDrv.variables
            for vv in drvVars:
                drvTargs = vv.targets
                for tt in drvTargs:
                    if tt.id_type=="ARMATURE":
                        try:
                            #bone target is the bone driving the driver
                            tt.id = armature.id_data.data
                        finally:
                            a=0
                    
    return

def saveShapeKeyValues(storeName):
    obj = bpy.context.active_object
    armature =obj.parent

    obDest=obj.parent

    if not obj.data: return
    if not obj.type=='MESH': return
    if not armature.type=="ARMATURE": return

    mesh=obj.data
    
    armature[storeName] ={}
    store=armature[storeName]

    if mesh.shape_keys:
        key_blocks=mesh.shape_keys.key_blocks
        
        for shape_key in key_blocks:
            if shape_key.name !="Basic":
                print(shape_key.name,shape_key.mute)
                store[shape_key.name]={"value":shape_key.value,"mute":shape_key.mute}
                    
    return


def restoreShapeKeyValues(storeName):
         
    obj = bpy.context.active_object
    armature =obj.parent


    if not obj.data: return
    if not obj.type=='MESH': return
    if not armature.type=="ARMATURE": return

    
    shape_keys=obj.data.shape_keys

    store=armature[storeName]
    
    for shapeKeyName in store:
        
        print(shapeKeyName)
        
        shape_key=shape_keys.key_blocks[shapeKeyName]
        shapeKeyValues=store[shapeKeyName]
        
        if shape_key and shapeKeyValues:
            if shape_key.name !="Basic":
                shape_key.value=shapeKeyValues["value"]
                shape_key.mute=shapeKeyValues["mute"]
    
    # Since this also unmutees muted shape keys, we do not longer need that store
    del armature[PK_SK_STORE_TOGGLE]                
    return

def copyShapekeyFolderStructure():
    import bpy

    active = bpy.context.active_object
    selected=[]
    context=bpy.context

    for ob in bpy.context.selected_objects:
        if ob!= active:
            ob[TREE_STORE_NAME] = active[TREE_STORE_NAME]

def isMuteToggled():
    obj = bpy.context.active_object
    armature =obj.parent
    
    if not obj.data: return
    if not obj.type=='MESH': return
    if not armature.type=="ARMATURE": return
    
    storeName=PK_SK_STORE_TOGGLE
    
    return storeName in armature

def toggleShapeKeysMute():
         
    obj = bpy.context.active_object
    armature =obj.parent


    if not obj.data: return
    if not obj.type=='MESH': return
    if not armature.type=="ARMATURE": return

    mesh=obj.data
    
    storeName=PK_SK_STORE_TOGGLE

    
    if not storeName in armature:
        print("Mute all keys")
        # No store, all are enabled. Store values, toggle
        saveShapeKeyValues(storeName)
        
        if mesh.shape_keys:
            key_blocks=mesh.shape_keys.key_blocks
            
            for shape_key in key_blocks:
                if shape_key.name !="Basic":
                    shape_key.mute=True
        # We now have stored keys. All are muted. Done            
        return
          
    store=armature[storeName]

    # Muted, recover from store
    for shapeKeyName in store:
        if shapeKeyName in mesh.shape_keys.key_blocks:

            if shapeKeyName =="Basic":
                continue

            shape_key=mesh.shape_keys.key_blocks[shapeKeyName]
            shapeKeyValues=store[shapeKeyName]
            
            if shape_key and shapeKeyValues:
                
                    # Restore mute
                    shape_key.mute=shapeKeyValues["mute"]
                    
    
    # Remove store
    del armature[storeName]
                    
    return


# ------------------------------------------------------------------------
# Zero All Sha pekeys
# ------------------------------------------------------------------------
class ShapekeyZeroOperator(bpy.types.Operator):
    """Set the value of all shape keys on the selected object to 0 (except Basis)."""
    bl_idname = "object.shapekey_zero"
    bl_label = "Zero all shapekeys"
    bl_description = "Set all shapekey values to 0 for the selected object"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if context.mode != 'OBJECT':
            self.report({'ERROR'}, "Operator must be run in Object mode.")
            return {'CANCELLED'}

        obj = context.view_layer.objects.active
        if obj is None:
            self.report({'ERROR'}, "No active object selected.")
            return {'CANCELLED'}

        if obj.type not in {'MESH', 'CURVE'}:
            self.report({'ERROR'}, "Active object must be a Mesh or Curve.")
            return {'CANCELLED'}

        if obj.data.shape_keys is None:
            self.report({'WARNING'}, "Active object has no shapekeys.")
            return {'CANCELLED'}

        count = 0
        for block in obj.data.shape_keys.key_blocks:
            if block.name == "Basis":
                continue
            block.value = 0.0
            count += 1

        self.report({'INFO'}, f"Set {count} shapekey(s) to 0.")
        return {'FINISHED'}

class ShapekeyZeroMutedOperator(bpy.types.Operator):
    """Set the value of all muted shape keys on the selected object to 0 (except Basis)."""
    bl_idname = "object.shapekey_muted_zero"
    bl_label = "Zero all muted shapekeys"
    bl_description = "Set all shapekey values to 0 for the selected object"
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        if context.mode != 'OBJECT':
            self.report({'ERROR'}, "Operator must be run in Object mode.")
            return {'CANCELLED'}

        obj = context.view_layer.objects.active
        if obj is None:
            self.report({'ERROR'}, "No active object selected.")
            return {'CANCELLED'}

        if obj.type not in {'MESH', 'CURVE'}:
            self.report({'ERROR'}, "Active object must be a Mesh or Curve.")
            return {'CANCELLED'}

        if obj.data.shape_keys is None:
            self.report({'WARNING'}, "Active object has no shapekeys.")
            return {'CANCELLED'}

        count = 0
        for block in obj.data.shape_keys.key_blocks:
            if block.name == "Basis" or not block.mute:
                continue
            block.value = 0.0
            count += 1

        self.report({'INFO'}, f"Set {count} shapekey(s) to 0.")
        return {'FINISHED'}


class SaveCurrentSettings(bpy.types.Operator):
    bl_idname = "wm.sk_save_settings"
    bl_label = "Save current state"
    bl_description="Store shapekey muted/unmuted/value state"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        saveShapeKeyValues(PK_SK_STORE)
        
        return {'FINISHED'}
    
class LinkArmature(bpy.types.Operator):
    bl_idname = "wm.sk_link_armature"
    bl_label = "Link drivers to Armature"
    bl_description="Link the drivers of the shape keys to the parent Armature"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        attachShapeKeysToParentArmature()
        restoreShapeKeyValues(PK_SK_STORE)
        
        return {'FINISHED'}
    
class RestoreShapeKeys(bpy.types.Operator):
    bl_idname = "wm.sk_restore"
    bl_label = "Restore saved state"
    bl_description="Restore shapekey muted/unmuted/value state"

    def execute(self, context):
        restoreShapeKeyValues(PK_SK_STORE)
        
        return {'FINISHED'}

class CopyShapeFolders(bpy.types.Operator):
    bl_idname = "wm.sk_copyfolders"
    bl_label = "Copy SK folders"
    bl_description="Restore settings from Armature"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        copyShapekeyFolderStructure()
        
        return {'FINISHED'}
    
class ToggleShapeKeyDisabled(bpy.types.Operator):
    bl_idname = "wm.sk_toggledisable"
    bl_label = "Toggle 'mute all'"
    bl_description="Toggle mute using saved settings from Armature"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(self, context):
        obj =  bpy.context.active_object
        valid_types = {'MESH', 'LATTICE', 'CURVE', 'SURFACE'}

        # Check if tree is based on current object, update flatlists
        if obj and isMuteToggled():
            self.bl_label = "Toggle to 'restore unmuted'"
        else:
            self.bl_label = "Toggle to 'mute all'"

        return obj and obj.type in valid_types

    def execute(self, context):
        active = bpy.context.active_object
        toggleShapeKeysMute()
        
        return {'FINISHED'}

class TransferVerteexGroupsToObjects(bpy.types.Operator):
    bl_idname = "wm.pk_transfer_vertex_groups"
    bl_label = "Transfer weight painting"
    bl_description="Transfer the main object weight paintings to sub-selection"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):

        active = bpy.context.active_object
        selected=[]

        for ob in bpy.context.selected_objects:
            if ob!= active:
                selected.append(ob)


        from .transfer import transferVertexGroups
        transferVertexGroups(context, active, selected, .01, False)
        
        return {'FINISHED'}
    
def draw_handle_shapekeys_buttonBox(self, context):

    if not context.active_object: return False

    layout = self.layout
    obj = bpy.context.active_object
    armature =obj.parent

    header = layout.row()
    
    placement_box = header.box()
    col = placement_box.column()
    col.label(text="Transfer/fix:")
    col.operator("object.shapekey_transfer", text="Copy selected shape keys to target(s)", icon="COPYDOWN")
    col.operator("wm.pk_transfer_vertex_groups")
    col.label(text="Fix:")
    col.operator(operator="wm.sk_link_armature",icon="ARMATURE_DATA")
    col.operator(operator="wm.sk_copyfolders",icon="ARMATURE_DATA")       
    
    
    hierarchy_box = header.box()
    col = hierarchy_box.column()

    col.label(text="Show/value:")
    if PK_SK_STORE_TOGGLE in armature:
        col.operator(operator="wm.sk_toggledisable",text='Unmute shape keys',icon="HIDE_OFF") # eye open
    if not PK_SK_STORE_TOGGLE in armature:
        col.operator(operator="wm.sk_toggledisable",text='Mute all shape keys',icon="HIDE_ON") # eye closed
    col.operator(operator="object.shapekey_muted_zero",icon="X")

    col.label(text="Store:")
    col.operator(operator="wm.sk_save_settings",icon="FILE_TICK")
    col.operator(operator="wm.sk_restore",icon="EXPORT")   
    
    selection_box = header.box()
    col = selection_box.column()
    col.operator("object.shapekey_zero", text="Set Keys to 0", icon="X")
    if not armature:
        col.label(text="Object is not attached to an armature")
        return
    if not armature.type=="ARMATURE":
        col.label(text="Parent needs to be an armature")
        return    

    if PK_SK_STORE_TOGGLE in armature:
        col.label(text="Unmute muted keys")

classList = (
    SaveCurrentSettings,
    LinkArmature,
    RestoreShapeKeys,
    ToggleShapeKeyDisabled,
    TransferVerteexGroupsToObjects,
    ShapekeyZeroOperator,
    ShapekeyZeroMutedOperator,
    CopyShapeFolders,


)



def register_handle_shapekeys_buttonBox():
    for cls in classList:
        register_class(cls)


def unregister_handle_shapekeys_buttonBox():
    for cls in reversed(classList):
        unregister_class(cls)

