from __future__ import annotations

import dataclasses
from copy import copy, deepcopy
from typing import Self


class baseclass_clonable:

    def clone(self, deep: bool = False) -> Self:
        """
        Clone a dataclass instance of type T into a new instance of the same type.

        - Copies every field declared on src's class (and its dataclass bases).
        - `deep=False` (default): shallow copy — mutable fields (list, dict,
        nested dataclass) are SHARED between src and the clone.
        - `deep=True`: deep copy — mutable fields are independent.

        Works with:
        - frozen dataclasses
        - slots dataclasses (Python 3.10+)
        - inheritance (fields from all dataclass bases are included)
        - init=False fields (copied via setattr, bypassing __init__)

        Raises TypeError if `src` is not a dataclass instance.
        """
        if not dataclasses.is_dataclass(self) or isinstance(self, type):
            raise TypeError(f"clone_dataclass() expected a dataclass instance, got {type(self).__name__}")

        cls = type(self)
        copier = deepcopy if deep else copy

        # Fast path: build kwargs from declared fields and call __init__.
        # Falls back to field-by-field setattr for init=False fields or frozen
        # classes that don't accept those in __init__.
        kwargs = {}
        post_init_fields = []

        for f in dataclasses.fields(cls):
            value = getattr(self, f.name)
            value = copier(value)
            if f.init:
                kwargs[f.name] = value
            else:
                post_init_fields.append((f.name, value))

        # Construct. __init__ runs (so invariants & __post_init__ execute).
        new_obj = cls(**kwargs)

        # Populate init=False fields (bypass __init__ / frozen check via object.__setattr__)
        for name, value in post_init_fields:
            object.__setattr__(new_obj, name, value)

        return new_obj