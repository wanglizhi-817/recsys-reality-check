"""Production-readiness audits for recommender-system changes."""

from .audit import AuditConfig, audit_file

__all__ = ["AuditConfig", "audit_file"]
__version__ = "0.2.2"
