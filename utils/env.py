from __future__ import annotations

import os
from typing import Optional


def env_required(name: str, required: bool = True) -> Optional[str]:
    value = os.environ.get(name)
    if (value is None or value == "") and required:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


