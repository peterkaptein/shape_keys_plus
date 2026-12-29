

def hex_to_rgba(hex_str, alpha=1.0):
    """Converts a hex color string (e.g. '#FF0000') to an RGBA tuple (0.0 - 1.0)."""
    hex_str = hex_str.lstrip("#")
    r = int(hex_str[0:2], 16) / 255.0
    g = int(hex_str[2:4], 16) / 255.0
    b = int(hex_str[4:6], 16) / 255.0
    return (r, g, b, alpha)
