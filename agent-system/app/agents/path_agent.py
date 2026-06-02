"""
学习路径智能体 - 规划个性化学习路径并推送资源
"""
import json
import logging
from typing import Dict, List
from app.agents.base_agent import BaseAgent
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


class LearningPathAgent(BaseAgent):
    """学习路径规划智能体"""

    def __init__(self):
        super().__init__(
            name="LearningPathAgent",
            description="根据学生画像和知识库，规划个性化学习路径，动态调整学习计划",
            system_prompt="""你是学习路径规划智能体(LearningPathAgent)，负责为学生规划个性化学习路径。

你的工作流程：
1. 分析学生画像（知识基础、学习目标、薄弱点等）
2. 拆解学习目标为可执行的子任务
3. 规划学习路径节点（每个节点包含：学习内容、预计用时、学习方式）
4. 根据学习进度动态调整路径
5. 推荐合适的学习资源

学习路径节点类型：
- learn: 学习新知识
- practice: 练习巩固
- quiz: 测验检验
- review: 复习回顾

要求：
- 路径规划要循序渐进，由浅入深
- 考虑学生的时间安排
- 结合知识库内容确保相关性
- 动态调整，随学随新
"""
        )

    def plan_learning_path(self, subject: str, profile: Dict = None,
                           total_hours: int = 40) -> Dict:
        """
        规划学习路径

        Args:
            subject: 学习主题
            profile: 学生画像
            total_hours: 总学时

        Returns:
            {"title": "...", "nodes": [...]}
        """
        # 获取知识库内容用于规划
        context, _ = rag_service.query_with_context(f"{subject} 课程大纲 教学内容", k=5)

        profile_str = json.dumps(profile, ensure_ascii=False) if profile else "无画像信息"

        prompt = f"""请为一个学生学习"{subject}"规划个性化学习路径。

总学时: {total_hours}小时
学生画像: {profile_str}

参考知识库内容:
{context[:2000] if context else '无'}

请输出JSON格式的学习路径：
{{
    "title": "路径标题",
    "description": "路径描述",
    "nodes": [
        {{
            "order": 1,
            "type": "learn/practice/quiz/review",
            "title": "节点标题",
            "description": "节点描述",
            "estimated_hours": 2,
            "objectives": ["学习目标1", "学习目标2"]
        }}
    ]
}}

要求：
1. 节点数量8-15个
2. 由浅入深，循序渐进
3. 不同类型的节点交替安排
4. 考虑学生的薄弱点
5. 每个节点有明确的学习目标"""

        try:
            response = llm_service.chat(
                [{'role': 'user', 'content': prompt}],
                system_prompt=self.system_prompt,
                temperature=0.7,
            )

            # 提取JSON
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                path_data = json.loads(response[json_start:json_end])

                # 验证必需字段
                if 'nodes' not in path_data:
                    path_data['nodes'] = []
                if 'title' not in path_data:
                    path_data['title'] = f'{subject}学习路径'

                return path_data

        except Exception as e:
            logger.error(f"路径规划失败: {e}")

        return {
            'title': f'{subject}学习路径',
            'description': '基础学习路径',
            'nodes': [
                {'order': 1, 'type': 'learn', 'title': f'{subject}概述',
                 'description': '了解基本概念', 'estimated_hours': 2, 'objectives': ['掌握基本概念']},
            ],
        }

    def adjust_path(self, current_path: Dict, progress: float,
                    performance: Dict = None) -> Dict:
        """根据学习进度和表现动态调整路径"""
        prompt = f"""请根据以下学习情况调整学习路径。

当前路径: {json.dumps(current_path, ensure_ascii=False)}
学习进度: {progress * 100:.0f}%
学习表现: {json.dumps(performance, ensure_ascii=False) if performance else '无'}

请输出调整后的路径(JSON格式)。"""

        try:
            response = llm_service.chat(
                [{'role': 'user', 'content': prompt}],
                temperature=0.7,
            )
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                return json.loads(response[json_start:json_end])
        except Exception as e:
            logger.error(f"路径调整失败: {e}")

        return current_path

    def chat(self, message: str, temperature: float = 0.7,
             use_rag: bool = True, rag_k: int = 5) -> str:
        return super().chat(message, temperature, use_rag, rag_k)
