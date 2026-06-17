"""
文档相关的请求/响应模型

=== 设计思路 ===
- 创建文档：需要 title、content，其他可选
- 更新文档：所有字段都可选（只传需要改的）
- 响应文档：包含所有字段，加上统计数据
"""

from datetime import datetime
from typing import Optional, List

from pydantic import BaseModel, Field


class DocumentCreate(BaseModel):
    """创建文档请求体"""
    title: str = Field(min_length=1, max_length=200, description="文档标题")
    content: str = Field(default="", description="文档内容（支持 Markdown）")
    doc_type: str = Field(default="note", description="文档类型：note/article/bookmark/idea/log")
    category: Optional[str] = Field(default=None, description="分类路径（不填则AI自动判断）")
    tags: List[str] = Field(default=[], description="标签列表", examples=[["python", "学习笔记"]])
    is_public: bool = Field(default=False, description="是否公开")
    summary: Optional[str] = Field(default=None, max_length=500, description="摘要（不填自动截取内容前200字）")


class DocumentUpdate(BaseModel):
    """更新文档请求体（所有字段可选）"""
    title: Optional[str] = Field(default=None, min_length=1, max_length=200, description="新标题")
    content: Optional[str] = Field(default=None, description="新内容")
    doc_type: Optional[str] = Field(default=None, description="新类型")
    category: Optional[str] = Field(default=None, description="新分类")
    tags: Optional[List[str]] = Field(default=None, description="新标签")
    is_public: Optional[bool] = Field(default=None, description="是否公开")
    summary: Optional[str] = Field(default=None, max_length=500, description="新摘要")


class DocumentResponse(BaseModel):
    """文档响应体"""
    id: str
    user_id: str
    title: str
    content: str
    doc_type: str
    category: str = "未分类"
    tags: List[str]
    is_public: bool
    summary: Optional[str] = None
    view_count: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class DocumentListResponse(BaseModel):
    """文档列表响应体（分页）"""
    items: List[DocumentResponse]
    total: int = Field(description="总数量")
    page: int = Field(description="当前页码")
    page_size: int = Field(description="每页数量")
