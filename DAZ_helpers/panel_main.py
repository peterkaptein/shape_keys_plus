import bpy  # type: ignore

from ..utils.class_registration_functions import register_class, unregister_class


class MainPanel(bpy.types.Panel):
    bl_label = "Main settings"
    bl_idname = "DAZ_PT_DAZhelpers_main"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'Character Workflow'

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        # ---------------------------
        # SHAPEKEY BOX
        # ---------------------------
        sk_box = layout.box()
        
        col = sk_box.column(align=True)

        col.label(text="Target / source:")
        col.prop(scene, "my_target_mesh", text="",icon="PROP_CON")
        
        col.separator()
        core_settings=bpy.context.scene.shape_keys_tools
        if core_settings:
            col.label(text="Transfer selected shape keys:")
            col.prop(core_settings, "copy_folder_structure")
            col.prop(core_settings, "overwrite_existing")

# ------------------------------------------------------------------------
# Register / Unregister
# ------------------------------------------------------------------------
classes = (
    MainPanel,
)

def register_DAZ_main_panel():
    for cls in classes:
        register_class(cls)

   


def unregister_DAZ_main_panel():
    for cls in classes:
        unregister_class(cls)

