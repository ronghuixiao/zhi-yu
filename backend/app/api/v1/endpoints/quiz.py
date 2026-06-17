"""
复习测验接口

AI 主动出题，帮助用户复习学过的知识。
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.deps import get_current_user
from app.db.session import get_session
from app.models.user import User
from app.sdk.agent import KnowledgeAgent

router = APIRouter()


class QuizQuestion(BaseModel):
    """测验题目"""
    question: str
    reference_answer: str
    source_doc_id: Optional[str] = None
    source_doc_title: Optional[str] = None


class QuizAnswer(BaseModel):
    """用户答案"""
    question: str
    reference_answer: str
    user_answer: str


class GradingResult(BaseModel):
    """评判结果"""
    score: int
    feedback: str
    correct_points: List[str]
    missing_points: List[str]


@router.get("/generate", response_model=List[QuizQuestion])
async def generate_quiz(
    category: Optional[str] = Query(default=None, description="指定分类"),
    count: int = Query(default=5, ge=1, le=10, description="题目数量"),
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    生成复习测验题

    AI 从知识库中出题，帮助你复习。
    可以指定分类（只从某个领域出题）或全部随机。
    """
    agent = KnowledgeAgent(current_user, session)
    questions = await agent.generate_quiz(category=category, count=count)
    return questions


@router.post("/grade", response_model=GradingResult)
async def grade_answer(
    body: QuizAnswer,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
):
    """
    评判复习答案

    用户回答问题后，AI 评判是否正确并给出反馈。
    """
    agent = KnowledgeAgent(current_user, session)
    result = await agent.grade_answer(
        question=body.question,
        reference_answer=body.reference_answer,
        user_answer=body.user_answer,
    )
    return result
