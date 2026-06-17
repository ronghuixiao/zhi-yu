/**
 * 复习测验页
 *
 * AI 从你的知识库中出题，帮你复习。
 * 你回答后，AI 评判并给出反馈。
 */

"use client";

import { useState } from "react";
import { useAuthStore } from "@/store/auth";

interface QuizQuestion {
  question: string;
  reference_answer: string;
  source_doc_id: string | null;
  source_doc_title: string | null;
}

interface GradingResult {
  score: number;
  feedback: string;
  correct_points: string[];
  missing_points: string[];
}

export default function QuizPage() {
  const { user } = useAuthStore();
  const [questions, setQuestions] = useState<QuizQuestion[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [userAnswer, setUserAnswer] = useState("");
  const [grading, setGrading] = useState<GradingResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [score, setScore] = useState(0);
  const [answered, setAnswered] = useState(0);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const token = localStorage.getItem("token");
      const res = await fetch("/api/v1/quiz/generate?count=5", {
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await res.json();
      setQuestions(data);
      setCurrentIndex(0);
      setUserAnswer("");
      setGrading(null);
      setScore(0);
      setAnswered(0);
    } catch {
      alert("生成题目失败");
    } finally {
      setGenerating(false);
    }
  };

  const handleGrade = async () => {
    if (!userAnswer.trim()) return;
    setLoading(true);
    try {
      const token = localStorage.getItem("token");
      const q = questions[currentIndex];
      const res = await fetch("/api/v1/quiz/grade", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: q.question,
          reference_answer: q.reference_answer,
          user_answer: userAnswer,
        }),
      });
      const result = await res.json();
      setGrading(result);
      setScore((prev) => prev + result.score);
      setAnswered((prev) => prev + 1);
    } catch {
      alert("评判失败");
    } finally {
      setLoading(false);
    }
  };

  const handleNext = () => {
    if (currentIndex < questions.length - 1) {
      setCurrentIndex((prev) => prev + 1);
      setUserAnswer("");
      setGrading(null);
    }
  };

  const currentQuestion = questions[currentIndex];

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <h1 className="text-2xl font-bold text-gray-900">📝 复习测验</h1>
        <button
          onClick={handleGenerate}
          disabled={generating}
          className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 text-sm"
        >
          {generating ? "生成中..." : "🎯 开始测验"}
        </button>
      </div>

      {questions.length === 0 ? (
        <div className="text-center py-16 text-gray-400">
          <p className="text-5xl mb-4">🧠</p>
          <p className="text-lg mb-2">点击"开始测验"，{user?.agent_name || "小知"}会从你的知识库中出题</p>
          <p className="text-sm">帮你巩固学过的知识</p>
        </div>
      ) : (
        <div className="max-w-2xl">
          {/* 进度 */}
          <div className="flex items-center justify-between mb-4 text-sm text-gray-500">
            <span>第 {currentIndex + 1} / {questions.length} 题</span>
            {answered > 0 && <span>平均分：{Math.round(score / answered)}/10</span>}
          </div>

          {/* 题目 */}
          <div className="bg-white rounded-xl border border-gray-200 p-6 mb-4">
            <p className="text-lg text-gray-900 mb-2">{currentQuestion.question}</p>
            {currentQuestion.source_doc_title && (
              <p className="text-xs text-gray-400">
                来源：{currentQuestion.source_doc_title}
              </p>
            )}
          </div>

          {/* 回答 */}
          {!grading && (
            <div className="mb-4">
              <textarea
                value={userAnswer}
                onChange={(e) => setUserAnswer(e.target.value)}
                placeholder="写下你的回答..."
                className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-blue-500 focus:border-transparent outline-none text-sm resize-none h-32"
              />
              <button
                onClick={handleGrade}
                disabled={loading || !userAnswer.trim()}
                className="mt-2 px-6 py-2 bg-green-600 text-white rounded-lg hover:bg-green-700 disabled:opacity-50 text-sm"
              >
                {loading ? "评判中..." : "提交答案"}
              </button>
            </div>
          )}

          {/* 评判结果 */}
          {grading && (
            <div className="bg-white rounded-xl border border-gray-200 p-6 mb-4">
              <div className="flex items-center gap-3 mb-4">
                <span className={`text-3xl font-bold ${grading.score >= 7 ? "text-green-600" : grading.score >= 4 ? "text-yellow-600" : "text-red-600"}`}>
                  {grading.score}/10
                </span>
                <span className="text-gray-500">{grading.feedback}</span>
              </div>

              {grading.correct_points.length > 0 && (
                <div className="mb-3">
                  <p className="text-sm font-medium text-green-700 mb-1">✅ 正确要点：</p>
                  <ul className="list-disc list-inside text-sm text-gray-600">
                    {grading.correct_points.map((p, i) => <li key={i}>{p}</li>)}
                  </ul>
                </div>
              )}

              {grading.missing_points.length > 0 && (
                <div className="mb-3">
                  <p className="text-sm font-medium text-red-700 mb-1">❌ 遗漏要点：</p>
                  <ul className="list-disc list-inside text-sm text-gray-600">
                    {grading.missing_points.map((p, i) => <li key={i}>{p}</li>)}
                  </ul>
                </div>
              )}

              <div className="mt-4 p-3 bg-gray-50 rounded-lg">
                <p className="text-sm font-medium text-gray-700 mb-1">📖 参考答案：</p>
                <p className="text-sm text-gray-600">{currentQuestion.reference_answer}</p>
              </div>

              {currentIndex < questions.length - 1 ? (
                <button
                  onClick={handleNext}
                  className="mt-4 px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm"
                >
                  下一题 →
                </button>
              ) : (
                <div className="mt-4 text-center">
                  <p className="text-lg font-medium text-gray-900 mb-2">测验完成！</p>
                  <p className="text-gray-500">平均分：{Math.round(score / answered)}/10</p>
                  <button
                    onClick={handleGenerate}
                    className="mt-4 px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 text-sm"
                  >
                    再来一轮
                  </button>
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
