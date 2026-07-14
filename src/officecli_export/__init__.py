"""基于 OfficeCLI 的中文公文 DOCX 导出运行时。"""

from .models import DocumentModel, ModelError


SCHEMA_VERSION = 1
MIN_OFFICECLI_VERSION = (1, 0, 135)


__all__ = [
    "DocumentModel",
    "MIN_OFFICECLI_VERSION",
    "ModelError",
    "SCHEMA_VERSION",
]
