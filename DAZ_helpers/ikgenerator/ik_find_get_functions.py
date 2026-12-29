
def get_ik_control_object(parent_collection, control_name, recursive=True):
    """
    Find an IK control object in a collection by a substring of its name.

    :param parent_collection: The bpy.types.Collection to search in
    :param control_name: Substring to match against object names
    :param recursive: If True, also search nested child collections
    :return: The first matching object, or None if not found
    """
    if parent_collection is None:
        raise ValueError("parent_collection is None")

    needle = control_name.lower()

    # Search the collection's own objects
    for obj in parent_collection.objects:
        if needle in obj.name.lower():
            return obj

    # Search nested collections
    if recursive:
        for child in parent_collection.children:
            found = get_ik_control_object(child, control_name, recursive=True)
            if found is not None:
                return found

    return None
