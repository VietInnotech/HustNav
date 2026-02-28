"""Pydantic response schemas for the HustNav API.

Provides typed, validated response models for auto-documentation
and contract enforcement. Follows FastAPI response_model convention.
Reference: https://fastapi.tiangolo.com/tutorial/response-model/
"""

from __future__ import annotations

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str


class ServiceInfoResponse(BaseModel):
    service: str
    status: str
