"""Reviewer result model."""
from __future__ import annotations

from typing import List

from pydantic import BaseModel


class ReviewResult(BaseModel):
    ok: bool = True
    issues: List[str] = []
