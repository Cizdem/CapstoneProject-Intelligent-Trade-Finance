"""Shared schema primitives used across all agent contracts.

Owned by Member 1. Everything in here is imported by the other schema
modules, so it must not import from any of them (keeps the dependency
graph acyclic).
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class TFBaseModel(BaseModel):
    """Base model for every trade-finance schema.

    `extra="forbid"` makes a typo in a field name fail loudly at the
    handoff that produced it, instead of silently dropping data and
    breaking a downstream agent.
    """

    model_config = ConfigDict(extra="forbid", use_enum_values=True)


class DocumentType(str, Enum):
    """The document kinds Agent A can classify in a Trade Bundle."""

    LETTER_OF_CREDIT = "letter_of_credit"
    COMMERCIAL_INVOICE = "commercial_invoice"
    BILL_OF_LADING = "bill_of_lading"
    PACKING_LIST = "packing_list"
    CERTIFICATE_OF_ORIGIN = "certificate_of_origin"
    INSPECTION_CERTIFICATE = "inspection_certificate"
    SANCTIONS_POLICY = "sanctions_policy"
    MANIFEST = "manifest"
    UNKNOWN = "unknown"


class Severity(str, Enum):
    """Severity shared by every Finding-producing agent."""

    CRITICAL = "critical"
    MAJOR = "major"
    MINOR = "minor"
    INFO = "info"


class RiskLevel(str, Enum):
    """Coarse risk tier used by intake heuristics and country screening."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class BoundingBox(TFBaseModel):
    """Position of a piece of text on a page, in PDF points.

    Origin is top-left. Produced by `parsing/pdf_parser.py` and carried
    through extraction and evidence so any finding can point back to the
    exact spot on the page it came from.
    """

    page: int = Field(..., ge=0, description="0-indexed page number")
    x0: float = Field(..., description="Left edge")
    y0: float = Field(..., description="Top edge")
    x1: float = Field(..., description="Right edge")
    y1: float = Field(..., description="Bottom edge")
