import os
import bpy


# 1. Helper to get your add-on's preferences safely from anywhere
def get_prefs(context=None):
    if context is None:
        context = bpy.context
    # __package__ works for both legacy add-ons and Blender 4.2+ Extensions
    addon_key = __package__ or __name__
    return context.preferences.addons[addon_key].preferences


# 2. Optional update callback: saves user preferences immediately when edited in a UI panel
def on_pref_updated(self, context):
    if context.preferences.use_preferences_save:
        bpy.ops.wm.save_userpref()


# 3. Define the persistent preferences class
class CLOTHING_AddonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__ or __name__

    default_DAZ_clothing_dir: bpy.props.StringProperty(
        name="Default DAZ_root Directory",
        description="Root folder containing your DAZ/3D clothing presets",
        subtype="DIR_PATH",  # Adds the folder browser icon automatically
        default="",
        update=on_pref_updated,
    )

    auto_fit_clothing: bpy.props.BoolProperty(
        name="Auto-Fit to Active Character",
        default=True,
        update=on_pref_updated,
    )

    # Drawn inside Edit > Preferences > Add-ons > [Your Add-on]
    def draw(self, context):
        layout = self.layout
        layout.prop(self, "default_clothing_dir")
        layout.prop(self, "auto_fit_clothing")


# 4. Use the persistent parameter inside an Operator
class CLOTHING_OT_ScanFolder(bpy.types.Operator):
    bl_idname = "clothing.scan_folder"
    bl_label = "Scan Clothing Folder"
    bl_description = "Read files from the saved default clothing directory"

    def execute(self, context):
        prefs = get_prefs(context)
        # Convert Blender relative paths ('//...') to an absolute OS path
        folder = bpy.path.abspath(prefs.default_clothing_dir)

        if not folder or not os.path.isdir(folder):
            self.report({"WARNING"}, "Set a valid Default Clothing Directory first.")
            return {"CANCELLED"}

        files = [f for f in os.listdir(folder) if f.lower().endswith(".duf")]
        self.report(
            {"INFO"},
            f"Found {len(files)} .duf files (Auto-Fit: {prefs.auto_fit_clothing})",
        )
        return {"FINISHED"}


# 5. Expose the same preference directly in your 3D Viewport N-Panel
class CLOTHING_PT_MainPanel(bpy.types.Panel):
    bl_label = "Clothing Loader"
    bl_idname = "CLOTHING_PT_main_panel"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Clothing"

    def draw(self, context):
        layout = self.layout
        prefs = get_prefs(context)

        # Users can pick/edit the folder directly in the N-panel, and it persists globally
        layout.prop(prefs, "default_clothing_dir", text="Folder")
        layout.prop(prefs, "auto_fit_clothing")
        layout.operator("clothing.scan_folder", icon="FILE_REFRESH")


classes = (
    CLOTHING_AddonPreferences,
    CLOTHING_OT_ScanFolder,
    CLOTHING_PT_MainPanel,
)


def register_preferences_panel():
    for cls in classes:
        bpy.utils.register_class(cls)


def unregister_preferences_panel():
    for cls in reversed(classes):
        bpy.utils.unregister_class(cls)
