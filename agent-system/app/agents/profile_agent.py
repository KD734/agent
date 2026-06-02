"""
学生画像智能体 - 通过自然语言对话构建动态学生画像
至少包含6个维度：知识基础、学习风格、认知水平、兴趣偏好、薄弱知识点、学习目标
"""
import json
import logging
from typing import Dict, List
from app.agents.base_agent import BaseAgent
from app.models import StudentProfile, StudentProfileDimension, User, db

logger = logging.getLogger(__name__)


class ProfileAgent(BaseAgent):
    """学生画像构建智能体"""

    # 预设的6个核心维度
    DIMENSIONS = {
        'knowledge_base': {'name': '知识基础', 'description': '学生的知识储备和先修课程基础'},
        'learning_style': {'name': '学习风格', 'description': '学生的学习偏好方式（视觉/听觉/阅读/实践等）'},
        'cognitive_level': {'name': '认知水平', 'description': '学生的认知层次（记忆/理解/应用/分析/评价/创造）'},
        'interests': {'name': '兴趣偏好', 'description': '学生感兴趣的技术领域和方向'},
        'weak_points': {'name': '薄弱知识点', 'description': '学生掌握不好的知识点和难点'},
        'learning_goals': {'name': '学习目标', 'description': '学生的学习目标和期望达成的能力'},
    }

    def __init__(self):
        super().__init__(
            name="ProfileAgent",
            description="通过对话构建和更新学生画像，包含知识基础、学习风格等6个以上维度",
            system_prompt="""你是学生画像智能体(ProfileAgent)，负责通过与学生的自然对话，动态构建和更新学生画像。

你需要在对话中自然收集以下6个维度的信息：
1. 知识基础 - 学生已掌握的知识和技能
2. 学习风格 - 学生偏好的学习方式（看视频、读文档、动手实践等）
3. 认知水平 - 学生的理解深度（识记、理解、应用、分析等）
4. 兴趣偏好 - 学生感兴趣的方向
5. 薄弱知识点 - 学生感到困难的知识点
6. 学习目标 - 学生想要达到的目标

交互要求：
- 通过自然对话收集信息，不要像问卷调查一样生硬提问
- 每次对话后更新画像，识别新信息
- 对模糊信息要进行追问确认
- 语气亲切、鼓励性，减少学生压力

输出格式要求：
在回复末尾，如果需要保存画像，请使用JSON格式：
[SAVE_PROFILE]{"dimension": "dimension_key", "value": "维度值", "score": 0-100}[/SAVE_PROFILE]
"""
        )

    def extract_profile_info(self, message: str, chat_response: str = '') -> Dict:
        """从对话中提取画像信息

        提取策略（按优先级）：
        1. 从 LLM 聊天响应的 [SAVE_PROFILE] 标签中解析
        2. 直接调用 LLM 提取 JSON
        3. 基于关键词的规则提取（离线也可使用）
        """
        dimensions = []
        key_map = {v['name']: k for k, v in self.DIMENSIONS.items()}

        # 策略1: 从聊天响应的 [SAVE_PROFILE] 标签解析
        if chat_response:
            import re
            pattern = r'\[SAVE_PROFILE\](.*?)\[/SAVE_PROFILE\]'
            matches = re.findall(pattern, chat_response, re.DOTALL)
            for match in matches:
                try:
                    data = json.loads(match.strip())
                    dim_key = data.get('dimension', data.get('dimension_key', ''))
                    eng_key = key_map.get(dim_key, dim_key)
                    if eng_key in self.DIMENSIONS:
                        dimensions.append({
                            'key': eng_key,
                            'value': data.get('value', ''),
                            'confidence': data.get('score', 50) / 100.0,
                        })
                except (json.JSONDecodeError, KeyError):
                    continue

        # 策略2: LLM提取
        if not dimensions:
            extract_prompt = f"""从用户对话中提取画像信息。

用户消息: "{message}"

当前维度要求：
1. knowledge_base (知识基础)
2. learning_style (学习风格)
3. cognitive_level (认知水平)
4. interests (兴趣偏好)
5. weak_points (薄弱知识点)
6. learning_goals (学习目标)

请提取提到的维度及其内容，只返回JSON：
{{"dimensions": [{{"key": "dimension_key", "value": "提取的内容", "confidence": 0-1}}]}}"""

            try:
                response = llm_service.chat(
                    [{'role': 'user', 'content': extract_prompt}],
                    temperature=0.3,
                )
                json_start = response.find('{')
                json_end = response.rfind('}') + 1
                if json_start >= 0 and json_end > json_start:
                    dimensions = json.loads(response[json_start:json_end]).get('dimensions', [])
            except Exception as e:
                logger.warning(f"LLM画像提取失败: {e}")

        # 策略3: 关键词规则提取（作为最后的兜底）
        if not dimensions:
            keyword_rules = {
                'knowledge_base': ['计算机', '编程', 'Python', 'Java', 'C++', '前端', '后端', '数据', '算法', '网络'],
                'learning_style': ['看视频', '视频', '动手', '实践', '看书', '阅读', '听课', '听讲'],
                'interests': ['感兴趣', '喜欢', '爱好', '热爱', '方向', '领域', '想做'],
                'weak_points': ['弱', '难', '不太懂', '不会', '不擅长', '薄弱', '吃力', '困难'],
                'learning_goals': ['目标', '想学', '希望', '达到', '成为', '掌握', '学会'],
            }
            for key, words in keyword_rules.items():
                if any(w in message for w in words):
                    dimensions.append({'key': key, 'value': message, 'confidence': 0.3})

            # 年级/专业通用提取
            import re
            grade_match = re.search(r'(大一|大二|大三|大四|研一|研二|研三)', message)
            major_match = re.search(r'(.+?)专业', message)
            if grade_match or major_match:
                info_parts = []
                if grade_match:
                    info_parts.append(f"年级:{grade_match.group(1)}")
                if major_match:
                    info_parts.append(f"专业:{major_match.group(1)}")
                if info_parts:
                    dimensions.append({
                        'key': 'knowledge_base',
                        'value': '; '.join(info_parts),
                        'confidence': 0.6,
                    })
                    if major_match:
                        dimensions.append({
                            'key': 'learning_goals',
                            'value': f'{major_match.group(1)}方向学习',
                            'confidence': 0.4,
                        })

        # 去重
        seen = set()
        unique_dims = []
        for d in dimensions:
            if d['key'] not in seen:
                seen.add(d['key'])
                unique_dims.append(d)

        return {'dimensions': unique_dims}

    def save_profile(self, user_id: int, dimension_key: str,
                     value: str, score: float = 0.0) -> bool:
        """保存画像维度到数据库"""
        try:
            profile = StudentProfile.query.filter_by(user_id=user_id).first()
            if not profile:
                profile = StudentProfile(user_id=user_id)
                db.session.add(profile)
                db.session.flush()

            # 更新或创建维度
            dim = StudentProfileDimension.query.filter_by(
                profile_id=profile.id,
                dimension_key=dimension_key,
            ).first()
            if not dim:
                dim = StudentProfileDimension(
                    profile_id=profile.id,
                    dimension_key=dimension_key,
                    dimension_name=self.DIMENSIONS.get(dimension_key, {}).get('name', dimension_key),
                )
                db.session.add(dim)

            dim.dimension_value = value
            dim.score = score
            dim.description = self.DIMENSIONS.get(dimension_key, {}).get('description', '')
            db.session.commit()
            return True
        except Exception as e:
            logger.error(f"保存画像失败: {e}")
            db.session.rollback()
            return False

    def chat(self, message: str, temperature: float = 0.7,
             use_rag: bool = False, rag_k: int = 3) -> str:
        """对话并自动提取画像信息"""
        # 提取画像信息
        profile_info = self.extract_profile_info(message)

        # 保存提取到的维度
        extracted_dims = profile_info.get('dimensions', [])
        dim_context = ""
        if extracted_dims:
            dim_context = "\n\n【已识别的画像信息】\n"
            for dim in extracted_dims:
                dim_context += f"- {self.DIMENSIONS.get(dim['key'], {}).get('name', dim['key'])}: {dim['value']} (置信度: {dim.get('confidence', 0.5)})\n"
            dim_context += "\n如需确认以上信息是否准确，可以在回复中提问。"

        # 添加系统提示促进画像构建
        enhanced_system = self.system_prompt
        if len(self.memory) < 4:
            enhanced_system += "\n\n当前为对话初期，请主动了解学生的专业背景、学习目标等画像信息。"

        # 获取回复
        response = super().chat(
            message + dim_context,
            temperature=temperature,
            use_rag=False,
        )

        return response

    def get_profile_summary(self, user_id: int) -> Dict:
        """获取用户画像摘要"""
        profile = StudentProfile.query.filter_by(user_id=user_id).first()
        if not profile:
            return {'exists': False, 'dimensions': {}}

        dims = {}
        for dim in profile.dimensions:
            dims[dim.dimension_key] = {
                'name': dim.dimension_name,
                'value': dim.dimension_value,
                'score': dim.score,
            }

        return {
            'exists': True,
            'major': profile.major,
            'grade': profile.grade,
            'dimensions': dims,
            'last_updated': profile.last_updated.isoformat() if profile.last_updated else None,
        }
