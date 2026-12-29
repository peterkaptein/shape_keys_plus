from ..DAZ_helpers.shapekeys.utils_shapekey_copy import *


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
