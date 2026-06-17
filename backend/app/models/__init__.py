"""
模型包初始化文件

导入所有数据模型，让 SQLModel 知道要管理哪些表。
当数据库初始化时（create_all），SQLModel 需要知道所有表的定义。
"""

from app.models.user import User
from app.models.document import Document
from app.models.conversation import Conversation, Message
from app.models.memory import Memory

__all__ = ["User", "Document", "Conversation", "Message", "Memory"]
