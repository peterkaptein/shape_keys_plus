def serialize_shapekey(mesh_obj,figure_id,shapekey,driver_data):
    basis = mesh_obj.data.shape_keys.key_blocks[0] # Basis is index 0
    mesh = mesh_obj.data
    
    # 1. Calculate vertex deltas (only for vertices that actually move)
    deltas = []
    vertex_count = len(mesh.vertices)
    shapekey_name=shapekey.name
    
    # Ensure the shape key has data for all vertices
    if len(shapekey.data) != vertex_count:
        raise ValueError("Shape key data size does not match mesh vertices.")

    for i in range(vertex_count):
        v_co = shapekey.data[i].co
        b_co = basis.data[i].co
        delta = v_co - b_co
        
        # Only include vertices that have moved (optimization)
        if delta.length > 1e-6:
            deltas.append([i, delta.x, delta.y, delta.z])

    if not deltas:
        print("utils_import_export - export_shapekey_to_dsf: Warning: Shape key has no deformation. Creating an empty morph.")

    # 2. Build the DSON structure
    # Based on the DSON modifier spec [citation:17][citation:23]
    morph_id = shapekey_name.replace(" ", "_").lower() # Sanitize ID
    
    dson_data = {
        "file_version": "0.6.0.0",
        "asset_info": {
            "id": f"/data/Blender/{figure_id}/Morphs/{morph_id}.dsf",
            "type": "modifier",
            "contributor": {"author": "Blender Export", "email": "", "website": ""},
            "revision": "1.0",
            "modified": "2024-01-01T00:00:00Z"
        },
        "modifier_library": [
            {
                "id": morph_id,
                "name": shapekey_name,
                "label": shapekey_name,
                "presentation": {
                    "type": "Modifier/Shape" # This makes it appear in the Shaping tab [citation:5]
                },
                "region": "Actor", # Or "Head", "Torso", etc. [citation:5]
                "group": "/Blender Exports",
                "channel": {
                    "id": "value",
                    "type": "float",
                    "min": 0.0,
                    "max": 1.0,
                    "value": 0.0
                },
                "morph": {
                    "vertex_count": vertex_count,
                    "deltas": {
                        "count": len(deltas),
                        "values": deltas
                    }
                },
                # This formula links the morph's value to the figure node [citation:23]
                "formulas": [
                    {
                        "output": f"#{figure_id}?{morph_id}/value",
                        "input": f"#{figure_id}?{morph_id}/value"
                    }
                ]
            }
        ],
        "blender_drivers":driver_data
    }
    return dson_data
