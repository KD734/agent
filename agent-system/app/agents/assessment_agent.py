"""
评估智能体 - 学习效果评估、知识掌握分析
"""
import json
import logging
from typing import Dict, List
from app.agents.base_agent import BaseAgent
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


class AssessmentAgent(BaseAgent):
    """学习效果评估智能体"""

    def __init__(self):
        super().__init__(
            name="AssessmentAgent",
            description="多维度评估学生学习效果，生成评估报告，动态调整学习方案",
            system_prompt="""你是学习评估智能体(AssessmentAgent)，负责对学生的学习效果进行多维度精准评估。

评估维度：
1. 知识掌握度 - 对各知识点的理解和记忆程度
2. 应用能力 - 知识迁移和实际应用能力
3. 分析能力 - 问题分析和逻辑推理能力
4. 学习效率 - 单位时间内的学习成果
5. 进步幅度 - 相比之前水平的提升

输出要求：
- 评估结果需有数据支撑
- 指出具体的优势和薄弱环节
- 给出可操作的改进建议
- 根据评估结果动态调整后续学习方案
"""
        )

    def generate_quiz(self, subject: str, num_questions: int = 10,
                      difficulty: str = 'medium',
                      profile: Dict = None) -> Dict:
        """
        生成测验题

        Args:
            subject: 科目
            num_questions: 题目数量
            difficulty: easy/medium/hard
            profile: 学生画像

        Returns:
            {"quiz": [{"question": "...", "options": [...], "answer": "...", "analysis": "..."}]}
        """
        context, _ = rag_service.query_with_context(f"{subject} 考试 练习", k=5)

        profile_str = json.dumps(profile, ensure_ascii=False) if profile else "无"

        prompt = f"""请生成一份{subject}的测验卷。

题目数量: {num_questions}
难度: {difficulty}
学生画像: {profile_str}

参考知识库内容:
{context[:2000] if context else '无'}

请输出JSON格式：
{{
    "title": "测验标题",
    "subject": "{subject}",
    "difficulty": "{difficulty}",
    "total_score": 100,
    "questions": [
        {{
            "id": 1,
            "type": "choice/fill/essay/coding",
            "question": "题目内容",
            "options": ["A. 选项A", "B. 选项B"],
            "score": 10,
            "answer": "参考答案",
            "analysis": "解析",
            "knowledge_point": "关联知识点"
        }}
    ]
}}

要求：
1. 包含至少3种题型
2. 题目覆盖核心知识点
3. 难度分布合理（易30%、中50%、难20%）
4. 参考答案和解析完整"""

        try:
            response = llm_service.chat(
                [{'role': 'user', 'content': prompt}],
                system_prompt=self.system_prompt,
                temperature=0.7,
            )
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                try:
                    return json.loads(response[json_start:json_end])
                except json.JSONDecodeError as je:
                    logger.error(f"测验JSON解析失败: {je}, 提取文本: {response[json_start:json_end][:200]}")
            else:
                logger.warning(f"测验未找到JSON, 响应前200字: {response[:200]}")
        except Exception as e:
            logger.error(f"测验生成失败: {e}")

        return {'title': f'{subject}测验', 'subject': subject, 'questions': []}

    def evaluate_answers(self, answers: List[Dict], quiz: Dict) -> Dict:
        """
        评估学生答案

        Args:
            answers: [{"question_id": 1, "student_answer": "..."}]
            quiz: 原测验题

        Returns:
            {"score": 85, "dimension_scores": {...}, "analysis": "...", "suggestions": "..."}
        """
        prompt = f"""请评估学生的测验答案。

测验: {json.dumps(quiz, ensure_ascii=False)}
学生答案: {json.dumps(answers, ensure_ascii=False)}

请输出JSON格式的评估结果：
{{
    "total_score": 总分,
    "dimension_scores": {{"dimension_name": 分数}},
    "knowledge_mastery": {{"知识点": 掌握度(0-100)}},
    "strengths": ["优势1", "优势2"],
    "weaknesses": ["薄弱点1", "薄弱点2"],
    "analysis": "综合分析",
    "suggestions": "改进建议"
}}"""

        try:
            response = llm_service.chat(
                [{'role': 'user', 'content': prompt}],
                temperature=0.5,
            )
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                return json.loads(response[json_start:json_end])
        except Exception as e:
            logger.error(f"答案评估失败: {e}")

        return {'total_score': 0, 'analysis': '评估失败', 'suggestions': '请重试'}

    def comprehensive_assessment(self, user_id: int, study_records: List[Dict],
                                  profile: Dict = None) -> Dict:
        """综合评估"""
        prompt = f"""请对学生进行综合学习评估。

学习记录: {json.dumps(study_records, ensure_ascii=False)}
学生画像: {json.dumps(profile, ensure_ascii=False) if profile else '无'}

请从以下维度进行全面评估：
1. 知识掌握度
2. 应用能力
3. 分析能力
4. 学习效率
5. 进步幅度

输出JSON：
{{
    "overall_score": 总体评分,
    "dimension_scores": {{}},
    "phase": "current/previous",
    "summary": "评估总结",
    "suggestions": ["建议1", "建议2"],
    "next_steps": ["下一步1", "下一步2"]
}}"""

        try:
            response = llm_service.chat(
                [{'role': 'user', 'content': prompt}],
                temperature=0.5,
            )
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                return json.loads(response[json_start:json_end])
        except Exception as e:
            logger.error(f"综合评估失败: {e}")

        return {'overall_score': 0, 'summary': '评估失败', 'suggestions': []}

    def chat(self, message: str, temperature: float = 0.7,
             use_rag: bool = True, rag_k: int = 5) -> str:
        return super().chat(message, temperature, use_rag, rag_k)
