"""Reusable access and ownership policies."""

from authorization.decisions import AccessDecision
from authorization.exceptions import AccessDeniedError, RoleAccessDeniedError
from authorization.gates import OwnershipGate, RoleGate
from authorization.policy import ResourcePolicy
from authorization.service import AccessGate, OwnershipAccessGate

__all__ = [
    "AccessDecision",
    "AccessDeniedError",
    "AccessGate",
    "OwnershipAccessGate",
    "OwnershipGate",
    "ResourcePolicy",
    "RoleAccessDeniedError",
    "RoleGate",
]
