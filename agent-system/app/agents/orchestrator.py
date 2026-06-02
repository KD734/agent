"""
编排智能体 - 多智能体系统的核心协调器
负责任务分发、智能体协同、工作流管理
"""
import json
import logging
from typing import Dict, List, Optional
from app.agents.base_agent import BaseAgent
from app.agents.profile_agent import ProfileAgent
from app.agents.content_agent import ContentAgent
from app.agents.path_agent import LearningPathAgent
from app.agents.tutor_agent import TutorAgent
from app.agents.assessment_agent import AssessmentAgent
from app.services.llm_service import llm_service

logger = logging.getLogger(__name__)


class AgentOrchestrator(BaseAgent):
    """多智能体编排器 - 核心协调者"""

    def __init__(self):
        super().__init__(
            name="Orchestrator",
            description="多智能体系统的核心协调者，负责理解用户意图、分发任务、汇总结果",
            system_prompt="""你是多智能体学习系统的核心编排器(Orchestrator)。
你的职责是：
1. 分析用户意图，判断需要调用哪个智能体
2. 协调多个智能体协同工作完成复杂任务
3. 汇总各智能体的输出，给用户统一的回复
4. 管理对话流程，确保任务高效完成

可用智能体：
- profile_agent: 学生画像智能体 - 通过对话构建和更新学生画像
- content_agent: 资源生成智能体 - 生成各类学习资源（文档、思维导图、练习、视频、代码等）
- path_agent: 学习路径智能体 - 规划个性化学习路径
- tutor_agent: 智能辅导智能体 - 答疑解惑
- assessment_agent: 评估智能体 - 学习效果评估

当用户请求涉及多个方面时，请协调多个智能体协作完成任务。"""
        )
        self.profile_agent = ProfileAgent()
        self.content_agent = ContentAgent()
        self.path_agent = LearningPathAgent()
        self.tutor_agent = TutorAgent()
        self.assessment_agent = AssessmentAgent()

    def get_agent(self, name: str) -> Optional[BaseAgent]:
        """根据名称获取智能体"""
        agents = {
            'profile_agent': self.profile_agent,
            'content_agent': self.content_agent,
            'path_agent': self.path_agent,
            'tutor_agent': self.tutor_agent,
            'assessment_agent': self.assessment_agent,
        }
        return agents.get(name)

    def route_request(self, message: str) -> Dict:
        """
        分析用户请求并路由到合适的智能体

        Returns:
            {"agent": "agent_name", "reason": "原因", "direct": bool}
        """
        # 规则匹配 + LLM判断
        keywords = {
            'profile_agent': ['画像', '我的情况', '了解我', '我的水平', '我的专业', '我的基础',
                               '学习风格', '认知水平', '我的兴趣', '我的目标', '我的弱点'],
            'content_agent': ['生成', '创建资源', '制作', '文档', '思维导图', '练习题',
                               '视频', '代码案例', '学习材料', '课件', '教案'],
            'path_agent': ['学习路径', '学习计划', '学习路线', '学习安排', '计划',
                            '先学什么', '怎么学', '学习顺序', '规划'],
            'tutor_agent': ['答疑', '辅导', '问题', '不懂', '帮我理解', '讲解',
                             '这个知识', '为什么', '怎么做', '教教'],
            'assessment_agent': ['评估', '测试', '考试', '检测', '测评', '考核',
                                  '我的水平', '学习效果', '进步', '成绩'],
        }

        for agent_name, words in keywords.items():
            for word in words:
                if word in message:
                    return {
                        'agent': agent_name,
                        'reason': f'检测到关键词"{word}"',
                        'direct': True,
                    }

        # 使用LLM判断
        routing_prompt = f"""分析用户消息，判断最适合处理该请求的智能体。

用户消息: "{message}"

可选智能体：
1. profile_agent - 学生画像构建和更新（用户想被了解、构建画像、记录信息）
2. content_agent - 学习资源生成（用户需要学习资料、练习题、课件等）
3. path_agent - 学习路径规划（用户询问学习路线、计划安排）
4. tutor_agent - 智能辅导答疑（用户提问、请求讲解、寻求帮助）
5. assessment_agent - 学习评估（用户想测试、评估水平）

请只返回JSON格式：{{"agent": "agent_name", "reason": "简短原因"}}"""

        try:
            response = llm_service.chat(
                [{'role': 'user', 'content': routing_prompt}],
                temperature=0.3,
            )
            # 提取JSON
            json_start = response.find('{')
            json_end = response.rfind('}') + 1
            if json_start >= 0 and json_end > json_start:
                result = json.loads(response[json_start:json_end])
                return {**result, 'direct': True}
        except Exception as e:
            logger.warning(f"路由判断失败: {e}")

        return {'agent': 'tutor_agent', 'reason': '默认路由到辅导智能体', 'direct': True}

    def process_message(self, user_id: int, message: str,
                        context: Dict = None) -> Dict:
        """
        处理用户消息 - 主入口

        Args:
            user_id: 用户ID
            message: 用户消息
            context: 上下文信息（包括当前画像等）

        Returns:
            {"response": "回复", "agent_used": "使用的智能体",
             "actions": [{"type": "action_type", "data": {...}}]}
        """
        context = context or {}

        # 路由请求
        route = self.route_request(message)
        agent = self.get_agent(route['agent'])

        if not agent:
            return {
                'response': '抱歉，我无法处理这个请求。请尝试其他问题。',
                'agent_used': 'none',
                'actions': [],
            }

        # 检查是否需要多智能体协作
        if self._needs_collaboration(message):
            return self._collaborative_process(user_id, message, context)

        # 单智能体处理
        try:
            # 注入画像上下文
            if context.get('profile'):
                contextual_msg = f"[当前画像: {json.dumps(context['profile'], ensure_ascii=False)}]\n{message}"
            else:
                contextual_msg = message

            response = agent.chat(contextual_msg, use_rag=True)

            # 提取动作（如果智能体有返回结构化动作）
            actions = self._extract_actions(agent, response)

            return {
                'response': response,
                'agent_used': route['agent'],
                'actions': actions,
            }
        except Exception as e:
            logger.error(f"智能体处理失败: {e}")
            return {
                'response': f'处理请求时遇到问题，请重试。错误: {str(e)}',
                'agent_used': route['agent'],
                'actions': [],
            }

    def _needs_collaboration(self, message: str) -> bool:
        """判断是否需要多智能体协作"""
        collaborative_keywords = ['帮我学习', '制定计划', '生成资源', '全面评估',
                                   '综合', '同时', '然后', '以及']
        return any(kw in message for kw in collaborative_keywords)

    def _collaborative_process(self, user_id: int, message: str,
                                context: Dict = None) -> Dict:
        """多智能体协作处理复杂任务"""
        context = context or {}
        results = []

        # 步骤1: 更新画像
        profile = self.profile_agent.chat(
            f"根据用户消息更新画像: {message}", use_rag=False
        )
        results.append({'agent': 'profile_agent', 'output': profile})

        # 步骤2: 根据用户意图调用相应智能体
        route = self.route_request(message)
        agent_map = {
            'content_agent': ('生成学习资源', self.content_agent),
            'path_agent': ('规划学习路径', self.path_agent),
            'assessment_agent': ('进行评估', self.assessment_agent),
        }

        if route['agent'] in agent_map:
            desc, agent = agent_map[route['agent']]
            result = agent.chat(f"请{desc}: {message}", use_rag=True)
            results.append({'agent': route['agent'], 'output': result})
        else:
            # 默认学习路径规划
            path_result = self.path_agent.chat(
                f"为用户规划学习路径: {message}", use_rag=True
            )
            results.append({'agent': 'path_agent', 'output': path_result})

        # 汇总
        summary = self._summarize_results(results, message)

        return {
            'response': summary,
            'agent_used': 'multi_agent',
            'actions': [{'type': 'multi_agent', 'data': results}],
        }

    def _summarize_results(self, results: List[Dict], original_message: str) -> str:
        """汇总多智能体结果"""
        summary_prompt = f"""用户请求: {original_message}

各智能体处理结果:
{chr(10).join([f'【{r["agent"]}】: {r["output"][:500]}' for r in results])}

请以统一的、友好的口吻整合以上结果回复用户。"""

        return llm_service.chat(
            [{'role': 'user', 'content': summary_prompt}],
            system_prompt="你是多智能体学习系统的总接口人，请用中文为用户汇总各模块的输出结果，要求条理清晰、自然流畅。",
        )

    def _extract_actions(self, agent: BaseAgent, response: str) -> List[Dict]:
        """从智能体回复中提取结构化动作"""
        actions = []
        action_patterns = {
            'save_profile': '保存画像',
            'generate_resource': '生成资源',
            'create_path': '创建路径',
            'create_assessment': '创建评估',
        }
        # 简单关键词匹配
        response_lower = response.lower()
        for action_type, keyword in action_patterns.items():
            if keyword in response_lower:
                actions.append({
                    'type': action_type,
                    'data': {'description': f'触发动作: {keyword}'},
                })
        return actions
