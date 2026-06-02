"""
基础智能体类 - 所有Agent的基类
"""
import logging
from typing import List, Dict, Optional
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


class BaseAgent:
    """智能体基类"""

    def __init__(self, name: str, description: str, system_prompt: str = None):
        self.name = name
        self.description = description
        self.system_prompt = system_prompt or self._default_system_prompt()
        self.memory: List[Dict] = []  # 短期记忆

    def _default_system_prompt(self) -> str:
        return f"你是{self.name}智能体，{self.description}。请基于你的角色定位完成相应任务。"

    def add_to_memory(self, role: str, content: str):
        """添加对话到记忆"""
        self.memory.append({'role': role, 'content': content})
        # 保持最近10轮
        if len(self.memory) > 20:
            self.memory = self.memory[-20:]

    def clear_memory(self):
        """清空记忆"""
        self.memory = []

    def chat(self, message: str, temperature: float = 0.7,
             use_rag: bool = False, rag_k: int = 3) -> str:
        """
        对话

        Args:
            message: 用户消息
            temperature: 温度
            use_rag: 是否使用RAG检索
            rag_k: 检索数量

        Returns:
            回复文本
        """
        self.add_to_memory('user', message)

        context = ""
        if use_rag:
            context, search_results = rag_service.query_with_context(message, k=rag_k)
            if context:
                context = f"\n\n【参考知识库内容】\n{context}\n\n请基于以上参考内容，结合你的专业知识来回答。"

        # 构建消息
        messages = []
        if context:
            messages.append({
                'role': 'user',
                'content': f'请先阅读以下参考信息，然后回答用户问题。\n{context}\n\n用户问题：{message}'
            })
        else:
            for m in self.memory[-6:]:  # 最近3轮对话
                messages.append(m)

        system = self.system_prompt
        if use_rag and context:
            system += "\n\n注意：请优先使用参考知识库中的内容来回答问题，确保准确性和相关性。如果参考内容不足以回答问题，可以结合你的知识进行补充，但需明确指出。"

        response = llm_service.chat(messages, system_prompt=system, temperature=temperature)
        self.add_to_memory('assistant', response)
        return response

    def generate_structured(self, prompt_template: str, temperature: float = 0.7,
                            **kwargs) -> str:
        """使用模板生成结构化内容"""
        from string import Template
        prompt = Template(prompt_template).safe_substitute(**kwargs)
        return llm_service.chat(
            [{'role': 'user', 'content': prompt}],
            system_prompt=self.system_prompt,
            temperature=temperature,
        )
