import numpy as np

def extract_shape_delta(source_obj, target_obj, shape_key_name="Delta_A"):
    """
    Copy vertex position deltas from mesh A to mesh B as a shape key.
    
    Args:
        mesh_a_obj: Source object (delta taken from here)
        mesh_b_obj: Target object (delta applied here)
        shape_key_name: Name for the created shape key
    
    Returns:
        The created shape key
    """
    # Validate inputs
    if source_obj.type != 'MESH' or target_obj.type != 'MESH':
        raise ValueError("Both objects must be meshes")
    
    mesh_a = source_obj.data
    mesh_b = target_obj.data
    
    if len(mesh_a.vertices) != len(mesh_b.vertices):
        raise ValueError(
            f"Vertex count mismatch: {len(mesh_a.vertices)} vs {len(mesh_b.vertices)}"
        )
    
    n_verts = len(mesh_a.vertices)
    
    # --- Fast bulk extraction using foreach_get (C-speed, avoids Python loops) ---
    coords_a = np.empty(n_verts * 3, dtype=np.float32)
    coords_b = np.empty(n_verts * 3, dtype=np.float32)
    mesh_a.vertices.foreach_get("co", coords_a)
    mesh_b.vertices.foreach_get("co", coords_b)
    
    coords_a = coords_a.reshape(n_verts, 3)
    coords_b = coords_b.reshape(n_verts, 3)
    
    # Delta from A, applied onto B's current positions
    delta = coords_a - coords_b
    new_coords = coords_b + delta  # = coords_a, but expressed as shape key target
    
    # --- Ensure shape key exists on B ---
    if mesh_b.shape_keys is None:
        target_obj.shape_key_add(name="Basis", from_mix=False)
    
    # Remove existing shape key with same name (avoid duplicates)
    if shape_key_name in mesh_b.shape_keys.key_blocks:
        target_obj.shape_key_remove(mesh_b.shape_keys.key_blocks[shape_key_name])
    
    # Create the shape key (relative to Basis)
    sk = target_obj.shape_key_add(name=shape_key_name, from_mix=False)
    
    # --- Fast bulk write of shape key coordinates ---
    # Shape key positions must be in Basis space; use B's current coords + delta.
    # Basis is B's rest position, so target = basis + delta.
    basis_coords = np.empty(n_verts * 3, dtype=np.float32)
    mesh_b.shape_keys.key_blocks["Basis"].data.foreach_get("co", basis_coords)
    basis_coords = basis_coords.reshape(n_verts, 3)
    
    target = basis_coords + delta
    sk.data.foreach_set("co", target.astype(np.float32).ravel())
    
    mesh_b.update()
    return sk


import bpy
import numpy as np

def bake_current_shape(mesh_obj, shape_key_name="Baked", apply_existing=False):
    """
    Bake the mesh's current evaluated shape (all active shape keys + modifiers
    applied to the evaluated mesh) into a new shape key.

    Args:
        mesh_obj: Object to bake (must be MESH).
        shape_key_name: Name for the new shape key.
        apply_existing: If True, the new key captures the fully evaluated
            (deformed) shape. If False, captures only shape-key mix
            (ignores modifiers).

    Returns:
        The created shape key.
    """
    if mesh_obj.type != 'MESH':
        raise ValueError("Object must be a mesh")

    mesh = mesh_obj.data
    n_verts = len(mesh.vertices)

    # --- Ensure Basis exists ---
    if mesh.shape_keys is None:
        mesh_obj.shape_key_add(name="Basis", from_mix=False)
    key_blocks = mesh.shape_keys.key_blocks

    # --- Get Basis coords (rest positions, shape-key space) ---
    basis_co = np.empty(n_verts * 3, dtype=np.float32)
    key_blocks["Basis"].data.foreach_get("co", basis_co)
    basis_co = basis_co.reshape(n_verts, 3)

    # --- Get the shape to bake ---
    if apply_existing:
        # Evaluated mesh: all shape keys + modifiers, in world/applied space.
        # Use the evaluated object via depsgraph — this is the only way to get
        # modifier results without manually evaluating each one.
        depsgraph = bpy.context.evaluated_depsgraph_get()
        eval_obj = mesh_obj.evaluated_get(depsgraph)
        eval_mesh = eval_obj.to_mesh(preserve_all_data_layers=False)
        try:
            target_co = np.empty(n_verts * 3, dtype=np.float32)
            eval_mesh.vertices.foreach_get("co", target_co)
            target_co = target_co.reshape(n_verts, 3)
        finally:
            eval_obj.to_mesh_clear()
        # Evaluated verts are in local space of the evaluated object; if the
        # object has a non-identity matrix, convert back to local (it's already
        # local — to_mesh returns local space). Nothing to do here.
    else:
        # Shape-key-only mix: read from the object's current vertex coords.
        # `mesh.vertices` reflects the shape-key mix when shape keys exist and
        # modifiers haven't been applied to the base mesh.
        target_co = np.empty(n_verts * 3, dtype=np.float32)
        mesh.vertices.foreach_get("co", target_co)
        target_co = target_co.reshape(n_verts, 3)

    # --- Remove existing key with same name (avoid duplicates) ---
    if shape_key_name in key_blocks:
        mesh_obj.shape_key_remove(key_blocks[shape_key_name])

    # --- Create the shape key (relative to Basis) ---
    sk = mesh_obj.shape_key_add(name=shape_key_name, from_mix=False)

    # --- Bulk-write absolute positions (shape keys store absolute coords,
    #     in Basis space — NOT deltas). This is the key correctness point. ---
    sk.data.foreach_set("co", target_co.astype(np.float32).ravel())

    # Match relative_key to Basis explicitly (default, but be safe)
    sk.relative_key = key_blocks["Basis"]

    mesh.update()
    return sk