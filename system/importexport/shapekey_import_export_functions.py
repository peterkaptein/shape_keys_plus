import gzip
import json
from pathlib import Path

from ...memory import *
from ...DAZ_helpers.utils.data_load_save_functions import ensure_directory
from .shapekey_drivers_serialize_deserialize_functions import (
    serialize_shapekey_driver,
)
from .shapekey_serialize_deserialize_functions import (
    serialize_shapekey,
)


def export_shapekey_to_json_file(
    mesh_obj, shapekey_name, output_root_path, figure_id, compress=False
):
    """
    Exports a Blender shape key as a DAZ .dsf morph file.

    :param mesh_obj: The mesh object containing the shape key.
    :param shapekey_name: Name of the shape key to export.
    :param output_path: Full file path to save the .dsf file.
    :param figure_id: The internal DAZ node ID (e.g., "Genesis8Female").
    :param compress: If True, gzip the output (standard for DAZ).
    """
    if (
        not mesh_obj.data.shape_keys
        or shapekey_name not in mesh_obj.data.shape_keys.key_blocks
    ):
        print(
            f"utils_import_export - export_shapekey_to_dsf: shapekey '{shapekey_name}' not found"
        )
        return

    shapekey = mesh_obj.data.shape_keys.key_blocks[shapekey_name]

    # get folder structure
    tree: PkTree = PkTree()
    tree.checkStatus(mesh_obj)
    tree_node = tree.getNodeByName(shapekey_name)
    ancesters = tree_node.getAncestryNames()

    target_folder = ancesters.join("/")

    output_path = Path.join(
        output_root_path, "shapekeys",target_folder, f"{shapekey_name}.dsf_shapekey"
    )

    driver_data = serialize_shapekey_driver(shapekey)
    dson_data = serialize_shapekey(mesh_obj, figure_id, shapekey, driver_data)

    # 3. Write the file
    # Ensure directory exists
    ensure_directory(output_path)

    json_str = json.dumps(dson_data, indent=2)

    # Create name

    if compress:
        # DAZ .dsf files are often gzipped [citation:8]
        with gzip.open(output_path, "wt", encoding="utf-8") as f:
            f.write(json_str)
    else:
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(json_str)

    print(
        f"utils_import_export - export_shapekey_to_dsf: Exported morph to: {output_path} ({'compressed' if compress else 'plain'})"
    )

