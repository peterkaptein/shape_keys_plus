
import bpy


def create_object_from_mesh_name(mesh_name, name=None, collection=None, location=(0, 0, 0)):
    """
    Create a new object reusing existing mesh data, identified by name.

    :param mesh_name: Name of an existing mesh datablock (str)
    :param name: Name for the new object (default: mesh_name)
    :param collection: Collection to link to (default: context scene collection)
    :param location: Initial location
    :return: The new object
    :raises KeyError: if no mesh with that name exists
    """
    mesh_data = bpy.data.meshes.get(mesh_name)
    if mesh_data is None:
        raise KeyError(f"No mesh named '{mesh_name}'")

    obj = bpy.data.objects.new(name=name or mesh_name, object_data=mesh_data)

    if collection is None:
        collection = bpy.context.scene.collection
    collection.objects.link(obj)

    obj.location = location
    return obj
