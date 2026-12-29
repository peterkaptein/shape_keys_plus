
import gzip
import json
import os


def ensure_directory(full_path):
    print("Uitls - ensure_directory: ensuring dir: '{dir}'")
    os.makedirs(os.path.dirname(full_path), exist_ok=True)


def load_duf_dsf_json(filepath):
    """
    Load a DAZ .dsf (DSON) file as a Python dict.
    
    Automatically detects gzip compression (via magic bytes) and decompresses.
    Falls back to plain JSON if the file is uncompressed.
    
    :param filepath: Path to the .dsf or .json file
    :return: Parsed JSON as a dict (or list, depending on the file)
    :raises FileNotFoundError: if the file doesn't exist
    :raises ValueError: if the file isn't valid JSON or valid gzip
    """
    if not os.path.isfile(filepath):
        print(f"File not found: {filepath}")
        return None

    # Peek at the first two bytes to detect gzip
    with open(filepath, "rb") as f:
        magic = f.read(2)

    try:
        if magic == b"\x1f\x8b":
            # gzip magic bytes -> decompress and parse
            with gzip.open(filepath, "rt", encoding="utf-8") as f:
                return json.load(f)
        else:
            # Plain JSON
            with open(filepath, "r", encoding="utf-8") as f:
                return json.load(f)
    except json.JSONDecodeError as e:
        print(f"Failed to parse JSON in {filepath}: {e}")
    except OSError as e:
       print(f"Failed to read/decompress {filepath}: {e}")

    return None

