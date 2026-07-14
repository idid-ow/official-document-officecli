"""基于 OfficeCLI 的中文公文 DOCX 导出运行时。"""

from .models import DocumentModel, ModelError


SCHEMA_VERSION = 1


__all__ = [
    "DocumentModel",
    "ModelError",
    "SCHEMA_VERSION",
]
