import bpy
from mathutils import Color


def preview_selected_regions(
    obj,
    vertex_indices,
    hex_color="#FF5500",
    attribute_name="PreviewColors",
    reset_others=False,
    default_color=(.8, .8, .8, 1.0),
    show_in_viewport=True,
):
    """
    Create/update a color attribute that paints the given vertex indices
    with `hex_color`, for preview in Object Mode.

    Parameters
    ----------
    obj : bpy.types.Object
        Mesh object.
    vertex_indices : iterable[int]
        Vertex indices to paint. A set, list, or any iterable of ints.
    hex_color : str
        Color as "#RRGGBB" or "RRGGBB". Alpha is 1.0.
    attribute_name : str
        Name of the color attribute (color attribute = vertex colors).
    reset_others : bool
        If True, all non-selected vertices are set to `default_color`.
        If False, their existing color is preserved (new attribute starts
        at `default_color`).
    default_color : tuple
        RGBA for non-selected vertices when initializing a new attribute.
    show_in_viewport : bool
        Switch the viewport to show the attribute (Object mode only).

    Returns
    -------
    bpy.types.Attribute
        The created/updated color attribute.
    """
    if obj.type != 'MESH':
        raise TypeError("obj must be a MESH object")

    me = obj.data
    n_verts = len(me.vertices)

    # ---- parse hex color ----
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        raise ValueError("hex_color must be #RRGGBB or #RGB")
    r = int(h[0:2], 16) / 255.0
    g = int(h[2:4], 16) / 255.0
    b = int(h[4:6], 16) / 255.0
    # Convert sRGB → linear (Blender color attributes are linear)
    sel_rgba = _srgb_to_linear_rgba(r, g, b, 1.0)

    # ---- find or create the color attribute ----
    attr = me.color_attributes.get(attribute_name)
    if attr is None:
        attr = me.color_attributes.new(
            name=attribute_name,
            type='FLOAT_COLOR',
            domain='CORNER',
        )
        # Initialize all corners to default_color
        for i in range(len(attr.data)):
            attr.data[i].color = default_color

    selected = set(vertex_indices)

    # ---- paint ----
    # Color attributes on CORNER domain: each corner belongs to a polygon
    # loop and has a vertex index. For vertex-domain, use 'POINT'.
    if attr.domain == 'CORNER':
        for poly in me.polygons:
            for li, vi in zip(poly.loop_indices, poly.vertices):
                if vi in selected:
                    attr.data[li].color = sel_rgba
                elif reset_others:
                    attr.data[li].color = default_color
    else:
        # POINT domain: one entry per vertex
        for vi in range(n_verts):
            if vi in selected:
                attr.data[vi].color = sel_rgba
            elif reset_others:
                attr.data[vi].color = default_color

    # ---- show in viewport ----
    if show_in_viewport:
        # Make this the active color attribute
        me.color_attributes.active_color = attr
        me.color_attributes.render_color_index = list(me.color_attributes).index(attr)
        # Object-mode viewport display: Attribute color type
        
        # Set the object's viewport display to "Attribute" color
        obj.color = (1.0, 1.0, 1.0, 1.0)  # fallback; the attribute drives display
        # For the viewport shading to actually show the attribute in
        # Object Mode, the user needs Solid shading with Color = Attribute
        # or Material Preview. We attempt to switch the scene overlay:
        try:
            for area in bpy.context.screen.areas:
                if area.type == 'VIEW_3D':
                    for space in area.spaces:
                        if space.type == 'VIEW_3D':
                            space.shading.color_type = 'VERTEX'
        except Exception:
            pass

    me.update()
    return attr


def _srgb_to_linear_rgba(r, g, b, a):
    """Convert sRGB [0..1] to linear [0..1] (what Blender expects)."""
    def to_linear(c):
        if c <= 0.04045:
            return c / 12.92
        return ((c + 0.055) / 1.055) ** 2.4
    return (to_linear(r), to_linear(g), to_linear(b), a)

def remove_preview(obj):
    preview_selected_regions(obj, [], reset_others=True, show_in_viewport=False)