"""
Entity package for atoll_streamer.

Architecture:
    All platform entities inherit from (PlatformEntity, AtollStreamerEntity).
    MRO order matters — platform-specific class first, then the integration base.
    Entities read data from coordinator.data and NEVER call the API client directly.
    Unique IDs follow the pattern: {entry_id}_{description.key}

See entity/base.py for the AtollStreamerEntity base class.
"""

from .base import AtollStreamerEntity

__all__ = ["AtollStreamerEntity"]
