import time

import bpy
from bpy.app.handlers import persistent


def force_ik_update(armature_obj=None):
    """
    Force Blender's IK solvers to update.

    Args:
        armature_obj: Optional armature object. If None, updates all armatures.

    Returns:
        None
    """
    if armature_obj is not None:
        armatures = [armature_obj]
    else:
        armatures = [obj for obj in bpy.data.objects if obj.type == "ARMATURE"]

    # Tag armatures for update on all relevant levels
    for arm in armatures:
        arm.update_tag()
        # Tag pose bones too (IK depends on pose state)
        if arm.pose:
            arm.pose.update_tag()
            for pbone in arm.pose.bones:
                pbone.update_tag()

    # Force depsgraph evaluation (this is what actually runs the IK solver)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()

    # Update view layer so the UI reflects the change
    bpy.context.view_layer.update()

    # Optional: trigger a redraw for viewport feedback
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


@persistent
def force_ik_update_scene(scene=None, depsgraph=None, redraw=True):
    scene = scene or bpy.context.scene
    start = time.perf_counter()

    # 1. Tagz armatures and objects referenced by IK targets/pole targets
    targets = set()
    for obj in scene.objects:
        if obj.type == 'ARMATURE':
            obj.update_tag()
            # Collect IK target objects from constraints
            for pbone in obj.pose.bones:
                for c in pbone.constraints:
                    if c.type == 'IK':
                        if c.target:
                            targets.add(c.target)
                        if getattr(c, "pole_target", None):
                            targets.add(c.pole_target)

    for t in targets:
        t.update_tag()

    # 2. Single depsgraph update
    depsgraph = depsgraph or bpy.context.evaluated_depsgraph_get()
    depsgraph.update()

    # 3. Redraw only if interactive
    if redraw and bpy.context.window_manager.windows:
        try:
            bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=1)
        except RuntimeError:
            pass

    elapsed = time.perf_counter() - start
    print(f"force_ik_update_scene took {elapsed:.6f} s ({elapsed * 1000:.3f} ms)")


def force_blender_to_update_IK_after_each_keyframe():
    # On frame-cahge:
    bpy.app.handlers.frame_change_post.append(force_ik_update_scene)
