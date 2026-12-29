import bpy  # type: ignore


def is_class_registered(cls):

    internal_classes = getattr(bpy.utils, "_class_list", [])

    # If the class itself exists in that collection list, it is registered.
    return cls in internal_classes


def is_class_unregistered(cls):
    """
    Checks if a Python class is completely unregistered / cleared out from Blender.

    Parameters:
        cls (class): The target Python class object to check.
    Returns:
        bool: True if completely clean/unregistered, False if still in memory.
    """
    # An item is unregistered if it fails the verification track of the registered state
    return not is_class_registered(cls)


def register_class(cls):
    """
    Registers a class with Blender if it is not already registered.

    Parameters:
        cls (class): The target Python class object to register.
    """
    if  not cls.is_registered:
        try:
            bpy.utils.register_class(cls)
            return True
        except RuntimeError as e:
            return False


def unregister_class(cls):
    """
    Registers a class with Blender if it is not already registered.

    Parameters:
        cls (class): The target Python class object to register.
    """
    print("unregistering class: '{cls.__name__}'")
    try:
        bpy.utils.unregister_class(cls)
    except AttributeError:
        print("error unregistering class: '{cls.__name__}'")
        return False


def delete_var(scope, name, full_thing):
    if hasattr(scope, name):
        del full_thing
