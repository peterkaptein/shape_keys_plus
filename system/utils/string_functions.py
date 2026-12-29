
import re
import unicodedata
from pathlib import Path


def strip_suffix(filepath: str) -> str:
    return str(Path(filepath).with_suffix(""))


# Matches a trailing ".NNN" suffix that Blender appends to duplicate names
_SUFFIX_RE = re.compile(r"^(.*?)(?:\.\d+)?$")

def _strip_blender_suffix(name):
    """Return the name with any trailing '.NNN' suffix removed."""
    return _SUFFIX_RE.match(name).group(1)

def ensure_utf8_name(node):
    # Instead of directly accessing node.name, handle encoding errors
    try:
        name = node.name
    except UnicodeDecodeError:
        node.name = node.name.encode('utf-8', errors='replace').decode('utf-8')


def make_filename_safe(name: str, replacement: str = "_", max_length: int = 200) -> str:
    # 1. Normalize Unicode (avoid weird characters causing issues on some file systems)
    name = unicodedata.normalize("NFC", name)
    
    # 2. Remove illegal characters (Windows is strictest: \ / : * ? " < > | and control chars)
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', replacement, name)
    
    # 3. Remove leading/trailing spaces and dots (Windows does not allow trailing dots/spaces)
    name = name.strip(" .")
    
    # 4. Handle Windows reserved names (CON, PRN, AUX, NUL, COM1-9, LPT1-9)
    reserved = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}
    if name.upper() in reserved:
        name = f"_{name}"
    
    # 5. Truncate length (leave room for extension; here we only truncate the base name)
    if len(name) > max_length:
        name = name[:max_length].rstrip(" .")
    
    # 6. If the result is empty, give a fallback name
    return name or "untitled"

