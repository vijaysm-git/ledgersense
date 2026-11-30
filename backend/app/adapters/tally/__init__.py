"""Tally HTTP/XML adapter."""

from .connector import (
    TallyClient,
    TallyConnectionError,
    TallyErrorResponse,
    TallyResponseError,
    TallyTimeout,
    TallyUnreachable,
)
from .guard import CompanyIdentityMissing, CompanyMismatch, validate_company, write_snapshot_after_company_check

__all__ = [
    "TallyClient",
    "TallyConnectionError",
    "TallyErrorResponse",
    "TallyResponseError",
    "TallyTimeout",
    "TallyUnreachable",
    "CompanyIdentityMissing",
    "CompanyMismatch",
    "validate_company",
    "write_snapshot_after_company_check",
]
