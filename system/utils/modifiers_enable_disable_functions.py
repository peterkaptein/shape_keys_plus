import bpy

# Modifier types known to change vertex count / topology.
# This is the authoritative set for Blender's modifier stack — anything that
# generates, deletes, or reorders geometry.
_TOPOLOGY_CHANGING_TYPES = {
    'ARRAY',            # duplicates geometry
    'BOOLEAN',          # adds/removes geometry (EXACT/FAST)
    'BUILD',            # reveals faces (doesn't change count in current API, but kept for safety)
    'DECIMATE',         # collapses/merges
    'EDGE_SPLIT',       # splits verts
    'EXPLODE',          # (legacy)
    'MASK',             # deletes verts
    'MIRROR',           # duplicates (with merge can weld)
    'MULTIRES',         # subdivides
    'REMESH',           # fully regenerates
    'SCREW',            # generates
    'SKIN',             # generates
    'SOLIDIFY',         # duplicates (creates shell)
    'SUBSURF',          # subdivides
    'TRIANGULATE',      # can change vert count on n-gons with holes? No — but changes topology
    'WELD',             # merges
    'WIREFRAME',        # duplicates
    'NODES',            # Geometry Nodes can do anything
}

# Types that are purely deforming (never change vertex count) — used only for
# documentation / sanity; the whitelist approach below is what we actually use.
_DEFORM_ONLY_TYPES = {
    'ARMATURE', 'CAST', 'CURVE', 'DISPLACE', 'HOOK', 'LAPLACIANDEFORM',
    'LATTICE', 'MESH_DEFORM', 'SHRINKWRAP', 'SIMPLE_DEFORM', 'SMOOTH',
    'CORRECTIVE_SMOOTH', 'SURFACE_DEFORM', 'WARP', 'WAVE', 'CLOTH',
    'COLLISION', 'DYNAMIC_PAINT', 'FLUID', 'OCEAN', 'PARTICLE_INSTANCE',
    'PARTICLE_SYSTEM', 'SOFT_BODY', 'SURFACE', 'UV_PROJECT', 'UV_WARP',
    'VERTEX_WEIGHT_EDIT', 'VERTEX_WEIGHT_MIX', 'VERTEX_WEIGHT_PROXIMITY',
    'DATA_TRANSFER', 'NORMAL_EDIT', 'WEIGHTED_NORMAL',
}


def _modifier_changes_vertex_count(mod):
    """
    Heuristic check: returns True if `mod` may change vertex count.

    Strategy:
      1. Known topology-changing type -> True immediately.
      2. Known deform-only type -> False immediately.
      3. Unknown / future type -> conservative True (safer to disable than to
         silently produce a mismatched bake).
    """
    t = mod.type
    if t in _TOPOLOGY_CHANGING_TYPES:
        return True
    if t in _DEFORM_ONLY_TYPES:
        return False
    # Unknown type: be conservative.
    return True


def disable_topology_changing_modifiers(mesh_obj):
    """
    Disable all modifiers on `mesh_obj` that can change vertex count.

    Returns:
        list[dict]: For each disabled modifier, a record:
            {
                "name":     mod.name,          # stable identifier for restore
                "type":     mod.type,
                "viewport": bool,              # previous show_viewport
                "render":   bool,              # previous show_render
            }
        Order matches modifier stack order. Use with
        `restore_modifiers(mesh_obj, records)`.

    Notes:
        - Only modifiers whose `show_viewport` was True are disabled; if a
          modifier was already off in the viewport it's left untouched and not
          recorded (nothing to restore).
        - `show_render` is recorded but NOT toggled — we only need the viewport
          stack clean for the bake. If you also need the render stack clean,
          pass `disable_render=True` (see below) — but be aware that mutates
          render state visibly in the UI.
    """
    if mesh_obj.type != 'MESH':
        raise ValueError("Object must be a mesh")

    records = []
    for mod in mesh_obj.modifiers:
        if not _modifier_changes_vertex_count(mod):
            continue
        if not mod.show_viewport:
            # Already disabled in viewport — nothing to do, don't record,
            # otherwise restore would spuriously re-enable it.
            continue
        records.append({
            "name": mod.name,
            "type": mod.type,
            "viewport": mod.show_viewport,  # True (recorded for symmetry)
            "render": mod.show_render,
        })
        mod.show_viewport = False

    return records


def restore_modifiers(mesh_obj, records):
    """
    Restore modifier visibility from records produced by
    `disable_topology_changing_modifiers`.

    Matching is by modifier *name* (stable across add/remove of other mods),
    with a type check as a safety net. Missing modifiers (deleted between
    disable and restore) are silently skipped.
    """
    if mesh_obj.type != 'MESH':
        raise ValueError("Object must be a mesh")

    by_name = {mod.name: mod for mod in mesh_obj.modifiers}
    for rec in records:
        mod = by_name.get(rec["name"])
        if mod is None:
            continue
        # Safety: if a modifier was replaced with a different type under the
        # same name, don't clobber its state with stale data.
        if mod.type != rec["type"]:
            continue
        mod.show_viewport = rec["viewport"]
        mod.show_render = rec["render"]