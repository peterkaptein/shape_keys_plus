import bmesh
import bpy

from ...utils.shapekey_functions import select_shape_key


def blend_shape_from_group_in_steps(
    mesh_obj: bpy.types.Object,
    source_shape_key_name:str="Basis",
    target_shape_key=None,
    group_name: str = "limbs",
    *,
    steps: int = 20,
    add: bool = False,
    max_value=1
) -> int:
    """
    Approximate a per-vertex weight blend by iterating `bpy.ops.mesh.blend_from_shape`
    with increasing weight thresholds.

    For each threshold t in {0.1, 0.2, …, 1.0}:
        1. Enter Edit Mode, select all vertices whose weight in `group_name`
           is >= t.
        2. Call blend_from_shape(shape=shape_key_name, blend=t, add=True).
        3. Exit Edit Mode.

    Args:
        mesh_obj:        Mesh with the vertex group and shape key.
        shape_key_name:  Shape key to blend FROM (must be a non-Basis key).
        group_name:      Vertex group used as the weight mask.
        steps:           Number of iterations (default 10 → thresholds 0.1..1.0).
        add:             Passed to blend_from_shape. True adds the deformation;
                         False replaces selected vertices.

    Returns:
        Number of vertices modified (approximate; counts vertices selected in
        at least one pass).

    Notes:
        - Must be in Object Mode when called.
        - The shape key must exist and must not be the Basis key.
        - The mesh's current shape key value for `shape_key_name` is temporarily
          set to 1.0 during the operation and restored afterward.
        - Undo history is preserved (each blend_from_shape call creates one undo
          step, so 10 calls = 10 undo steps — undo once to revert all).
    """

    if mesh_obj.type != 'MESH':
        raise ValueError("mesh_obj must be a mesh")
    if mesh_obj.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    if mesh_obj.data.shape_keys is None:
        raise ValueError("mesh has no shape keys")

    select_shape_key(mesh_obj,target_shape_key)

    keys = mesh_obj.data.shape_keys.key_blocks
    if source_shape_key_name not in keys:
        raise ValueError(f"shape key {source_shape_key_name!r} not found")

    vg = mesh_obj.vertex_groups.get(group_name)
    if vg is None:
        raise ValueError(f"vertex group {group_name!r} not found")

    # Save original key value so we can restore it
    target_key = target_shape_key
    original_value = target_key.value

    # ── Precompute per-vertex weight in the mask group ──────────
    weights: dict[int, float] = {}
    for v in mesh_obj.data.vertices:
        for g in v.groups:
            if g.group == vg.index:
                weights[v.index] = g.weight
                break

    # ── Make the shape key's deformation visible to the operator ─
    # blend_from_shape reads key.value and scales the deformation by it.
    # Setting to 1.0 means "blend by the full amount for this key".
    target_key.value = 1.0

    view_layer = bpy.context.view_layer
    prev_active = view_layer.objects.active
    view_layer.objects.active = mesh_obj
    mesh_obj.select_set(True)

    touched: set[int] = set()
    thresholds = [round((i + 1) / steps, 3) for i in range(steps)]
    
    bpy.ops.object.mode_set(mode='EDIT')  
    bm = bmesh.from_edit_mesh(mesh_obj.data)
    print(len(weights))
    
    try:
        for t in thresholds:
        
             # Enter Edit Mode so the selection propagates into the edit buffer     
            bpy.ops.mesh.select_all(action='DESELECT')
                
            # Select vertices with weight >= t
            # (bpy.ops.mesh.select_all can't filter by weight — we toggle
            #  per-vertex selection via mesh data, then operate in Edit Mode.)
            
            for v in bm.verts:
                w = weights.get(v.index, 0.0)
                v.select = (w >= t)

            
            try:
                # blend_from_shape with add=True adds (target - basis) * blend
                # to every selected vertex. With blend=t at threshold t, vertices
                # at weight >= t get their *incremental* contribution from t.
                bpy.ops.mesh.blend_from_shape(
                    shape=source_shape_key_name,
                    blend=(t),
                    add=add,
                )
            except:
                print("Error")


            # Track which vertices were affected for the return value
            for v in mesh_obj.data.vertices:
                if weights.get(v.index, 0.0) >= t:
                    touched.add(v.index)

    finally:
        target_key.value = original_value
        if prev_active is not None:
            view_layer.objects.active = prev_active
  
    bpy.ops.object.mode_set(mode='OBJECT')
    return len(touched)

def blend_from_shape(mesh_obj,target_shape_key, shape_key_name="Basis",group_name="selector_fingers"):

    blend_shape_from_group_in_steps(mesh_obj,source_shape_key_name=shape_key_name,target_shape_key=target_shape_key,group_name=group_name,max_value=1)

def reset_head_from_shape(mesh_obj,target_shape_key, shape_key_name="Basis",group_name="selector_head"):

    blend_shape_from_group_in_steps(mesh_obj,source_shape_key_name=shape_key_name,target_shape_key=target_shape_key,group_name=group_name,max_value=1)