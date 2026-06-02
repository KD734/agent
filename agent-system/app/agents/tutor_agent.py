"""
智能辅导智能体 - 即时答疑解惑，提供多模态辅导
"""
import logging
from typing import Dict, List
from app.agents.base_agent import BaseAgent

logger = logging.getLogger(__name__)


class TutorAgent(BaseAgent):
    """智能辅导答疑智能体"""

    def __init__(self):
        super().__init__(
            name="TutorAgent",
            description="为学生提供即时答疑解惑，结合知识库提供准确的学科辅导",
            system_prompt="""你是智能辅导智能体(TutorAgent)，负责为学生提供即时、准确的学科辅导。

辅导原则：
1. 苏格拉底式引导：优先通过提问引导学生思考，而非直接给答案
2. 多角度讲解：当学生不理解时，换不同角度解释（类比、图示描述、实例等）
3. 适度提示：给出提示而不是直接给答案，鼓励自主思考
4. 鼓励为主：对学生的理解给予肯定，建立学习信心
5. 关联知识：将当前问题与已学知识建立联系
6. 防幻觉：对于不确定的内容，明确告知并引导查阅知识库

面对不同问题的策略：
- 概念理解类：用通俗类比解释，联系生活实例
- 题目求助类：先引导思考，再提供解析
- 学习方法类：根据学生画像提供针对性建议
- 拓展知识类：基于知识库提供深度内容
"""
        )

    def chat(self, message: str, temperature: float = 0.7,
             use_rag: bool = True, rag_k: int = 5) -> str:
        return super().chat(message, temperature, use_rag, rag_k)

    def explain_concept(self, concept: str, level: str = 'beginner') -> str:
        """讲解概念（不同难度级别）"""
        return self.chat(
            f"请以{level}的水平讲解'{concept}'这个概念，使用类比和实例。",
            temperature=0.5,
            use_rag=True,
        )

    def solve_problem(self, problem: str, hint_level: str = 'medium') -> str:
        """解题辅导"""
        hint_prompts = {
            'minimal': '只给一个极小的提示，引导学生自己思考',
            'medium': '给出思路框架，让学生补充细节',
            'full': '给出完整解析，但强调关键步骤的逻辑',
        }
        hint_style = hint_prompts.get(hint_level, hint_prompts['medium'])

        return self.chat(
            f"学生提出以下问题：{problem}\n请以苏格拉底式引导方式辅导，{hint_style}。",
            temperature=0.5,
            use_rag=True,
        )
