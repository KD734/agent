"""
内容生成智能体 - 生成多种类型的学习资源
支持类型：文档、思维导图、练习题、视频脚本、代码案例、拓展阅读
"""
import json
import logging
from typing import List, Dict
from app.agents.base_agent import BaseAgent
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service

logger = logging.getLogger(__name__)


class ContentAgent(BaseAgent):
    """学习资源生成智能体"""

    RESOURCE_TYPES = {
        'document': '专业课程讲解文档',
        'mindmap': '知识点思维导图',
        'exercise': '练习题目及参考答案',
        'video_script': '多模态教学视频脚本',
        'code': '代码实操案例',
        'reading': '拓展阅读材料',
    }

    def __init__(self):
        super().__init__(
            name="ContentAgent",
            description="生成各类个性化学习资源，包括文档、思维导图、练习题、视频脚本、代码案例等",
            system_prompt="""你是内容生成智能体(ContentAgent)，负责根据学生画像和学习需求生成个性化学习资源。

你可以生成以下类型的资源：
1. document - 专业课程讲解文档（结构化、层次分明）
2. mindmap - 知识点思维导图（Markdown格式，含层级关系）
3. exercise - 练习题目（选择题、填空题、简答题、编程题等）
4. video_script - 教学视频脚本（含画面描述和旁白）
5. code - 代码实操案例（含完整代码和解析）
6. reading - 拓展阅读材料

要求：
- 内容必须与知识库保持关联性和准确性
- 根据学生画像调整内容的难度和风格
- 代码案例需要可运行、有注释
- 练习题需要包含参考答案和解析
"""
        )

    def generate_resource(self, resource_type: str, topic: str,
                          student_profile: Dict = None,
                          difficulty: int = 3) -> Dict:
        """
        生成指定类型的资源

        Args:
            resource_type: 资源类型
            topic: 主题
            student_profile: 学生画像
            difficulty: 难度 1-5

        Returns:
            {"type": "resource_type", "title": "...", "content": "...", ...}
        """
        # 获取知识库上下文
        context, _ = rag_service.query_with_context(topic, k=5)

        # 构建画像上下文
        profile_context = ""
        if student_profile:
            dims = student_profile.get('dimensions', {})
            profile_context = f"""
学生画像信息：
- 知识基础: {dims.get('knowledge_base', {}).get('value', '未知')}
- 学习风格: {dims.get('learning_style', {}).get('value', '未知')}
- 认知水平: {dims.get('cognitive_level', {}).get('value', '未知')}
- 兴趣偏好: {dims.get('interests', {}).get('value', '未设置')}
- 薄弱知识点: {dims.get('weak_points', {}).get('value', '未知')}
"""

        templates = {
            'document': self._document_prompt(),
            'mindmap': self._mindmap_prompt(),
            'exercise': self._exercise_prompt(),
            'video_script': self._video_script_prompt(),
            'code': self._code_prompt(),
            'reading': self._reading_prompt(),
        }

        prompt_template = templates.get(resource_type, self._document_prompt())

        prompt = f"""{prompt_template}

主题: {topic}
难度级别: {difficulty}/5
{profile_context}

参考知识库内容:
{context[:2000] if context else '无相关知识库内容'}
"""
        try:
            response = llm_service.chat(
                [{'role': 'user', 'content': prompt}],
                system_prompt=self.system_prompt,
                temperature=0.7,
            )

            # 提取标题（第一行）
            lines = response.strip().split('\n')
            title = lines[0].replace('#', '').strip() if lines else topic
            if not title or len(title) > 100:
                title = topic

            return {
                'type': resource_type,
                'title': title,
                'content': response,
                'topic': topic,
                'difficulty': difficulty,
                'generated_by': 'content_agent',
            }
        except Exception as e:
            logger.error(f"资源生成失败: {e}")
            return {
                'type': resource_type,
                'title': topic,
                'content': f'资源生成失败: {str(e)}',
                'topic': topic,
                'difficulty': difficulty,
                'error': str(e),
            }

    def chat(self, message: str, temperature: float = 0.7,
             use_rag: bool = True, rag_k: int = 5) -> str:
        return super().chat(message, temperature, use_rag, rag_k)

    def _document_prompt(self) -> str:
        return """请生成一份专业课程讲解文档，要求：
1. 结构清晰，包含：概述、核心概念详解、案例分析、要点总结
2. 内容准确，与知识库保持一致
3. 标注重点和难点
4. 语言通俗易懂，适当举例"""

    def _mindmap_prompt(self) -> str:
        return """请生成一份知识点思维导图，使用Markdown格式（多级列表），要求：
1. 中心主题明确
2. 层次结构合理（至少3层）
3. 包含关键概念、子主题、重要细节
4. 标注知识点之间的联系"""

    def _exercise_prompt(self) -> str:
        return """请生成一套练习题目，要求：
1. 包含至少3种题型（选择题、填空题、简答题、编程题等）
2. 每种题型至少2道题
3. 难度递增
4. 每题包含：题目、参考答案、解析
5. 标注题目对应的知识点"""

    def _video_script_prompt(self) -> str:
        return """请生成一份教学视频脚本，要求：
1. 时长约5-8分钟
2. 格式：时间轴 | 画面描述 | 旁白/对话 | 字幕
3. 包含：引入、知识讲解、案例演示、总结
4. 画面描述要具体，便于后期制作"""

    def _code_prompt(self) -> str:
        return """请生成一个完整的代码实操案例，要求：
1. 包含完整可运行代码
2. 代码有详细中文注释
3. 包含：需求描述、代码实现、运行结果示例、关键点解析
4. 注重代码规范和最佳实践"""

    def _reading_prompt(self) -> str:
        return """请生成一份拓展阅读材料，要求：
1. 主题相关的深度内容
2. 包含：内容概述、核心观点、与课程知识点的联系
3. 推荐进一步阅读的资源
4. 标注适合的阅读人群"""
