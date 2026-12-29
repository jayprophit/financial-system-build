"""Universal Document-to-Architecture Engineering Protocol v1.0.

EKEA (Engineering Knowledge & Architecture Engine) turns documents, notes,
research, specifications, code and existing registries into structured,
traceable, reusable engineering building blocks.

Pure Python standard library. No third-party dependencies.
"""

__version__ = "1.0.0"
PROTOCOL_VERSION = "1.0"
SCHEMA_VERSION = "1.0.0"

from .ids import REGISTRIES, PREFIX_BY_KIND  # noqa: F401
