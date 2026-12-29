
def is_locked(axis, obj):
    if axis == "x":
        return is_rotation_x_locked(obj)
    if axis == "y":
        return is_rotation_y_locked(obj)
    if axis == "z":
        return is_rotation_z_locked(obj)


def is_location_x_locked(obj):
    return bool(obj.lock_location[0])


def is_location_y_locked(obj):
    return bool(obj.lock_location[1])


def is_location_z_locked(obj):
    return bool(obj.lock_location[2])


def is_rotation_x_locked(obj):
    return bool(obj.lock_rotation[0])


def is_rotation_y_locked(obj):
    return bool(obj.lock_rotation[1])


def is_rotation_z_locked(obj):
    return bool(obj.lock_rotation[2])


def can_move(obj):
    return not (
        is_location_x_locked(obj)
        and is_location_y_locked(obj)
        and is_location_z_locked(obj)
    )

