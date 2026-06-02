"""
LLM服务模块 - 封装讯飞星火大模型API
支持同步调用、流式调用、多轮对话
"""
import json
import logging
from typing import Generator, Optional
from flask import current_app

from langchain_community.llms import SparkLLM
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate

logger = logging.getLogger(__name__)


class LLMService:
    """大模型服务 - 讯飞星火"""

    def __init__(self, app=None):
        self._llm = None
        if app:
            self.init_app(app)

    def init_app(self, app):
        """从Flask应用配置初始化"""
        self._llm = self._create_llm(
            app.config.get('SPARK_APP_ID'),
            app.config.get('SPARK_API_KEY'),
            app.config.get('SPARK_API_SECRET'),
            app.config.get('SPARK_API_URL'),
            app.config.get('SPARK_DOMAIN'),
        )

    def _create_llm(self, app_id: str, api_key: str, api_secret: str,
                    api_url: str, domain: str,
                    temperature=0.7, top_k=3, max_tokens=2048) -> Optional[SparkLLM]:
        """创建星火LLM实例"""
        if not all([app_id, api_key, api_secret]):
            logger.warning("讯飞星火API配置不完整，将使用模拟模式")
            return None
        try:
            return SparkLLM(
                spark_app_id=app_id,
                spark_api_key=api_key,
                spark_api_secret=api_secret,
                spark_api_url=api_url,
                spark_llm_domain=domain,
                temperature=temperature,
                top_k=top_k,
                timeout=120,
                model_kwargs={'max_tokens': max_tokens, 'temperature': temperature, 'top_k': top_k},
            )
        except Exception as e:
            logger.error(f"初始化星火LLM失败: {e}")
            return None

    @property
    def llm(self) -> Optional[SparkLLM]:
        if self._llm is None:
            try:
                from flask import current_app
                self.init_app(current_app)
            except Exception as e:
                logger.error(f"懒初始化LLM失败: {e}")
                import traceback
                traceback.print_exc()
        return self._llm

    def chat(self, messages: list, system_prompt: str = None,
             temperature: float = 0.7, max_tokens: int = 2048) -> str:
        """
        同步对话

        Args:
            messages: 消息列表 [{"role": "user"/"assistant", "content": "..."}]
            system_prompt: 系统提示词
            temperature: 温度参数
            max_tokens: 最大输出token数

        Returns:
            模型回复文本
        """
        if self.llm:
            # 重试2次
            for attempt in range(2):
                try:
                    self.llm.temperature = temperature
                    self.llm.model_kwargs.update({
                        'max_tokens': max_tokens,
                        'temperature': temperature,
                    })

                    # 构建消息
                    langchain_messages = []
                    if system_prompt:
                        langchain_messages.append(SystemMessage(content=system_prompt))
                    for msg in messages:
                        if msg['role'] == 'user':
                            langchain_messages.append(HumanMessage(content=msg['content']))
                        elif msg['role'] == 'assistant':
                            langchain_messages.append(AIMessage(content=msg['content']))

                    prompt = ChatPromptTemplate.from_messages(langchain_messages)
                    chain = prompt | self.llm
                    response = chain.invoke({})
                    text = response.content if hasattr(response, 'content') else str(response)
                    if text and text.strip():
                        return text
                    if attempt == 0:
                        logger.warning("LLM返回空结果，重试中...")
                        continue
                except Exception as e:
                    logger.error(f"星火API调用失败(第{attempt+1}次): {e}")
                    if attempt == 0:
                        continue
                    return self._fallback_chat(messages, system_prompt)
            return self._fallback_chat(messages, system_prompt)
        else:
            return self._fallback_chat(messages, system_prompt)

    def stream_chat(self, messages: list, system_prompt: str = None,
                    temperature: float = 0.7) -> Generator[str, None, None]:
        """
        流式对话

        Args:
            messages: 消息列表
            system_prompt: 系统提示词

        Yields:
            文本片段
        """
        if self.llm:
            try:
                self.llm.temperature = temperature
                self.llm.streaming = True

                langchain_messages = []
                if system_prompt:
                    langchain_messages.append(SystemMessage(content=system_prompt))
                for msg in messages:
                    if msg['role'] == 'user':
                        langchain_messages.append(HumanMessage(content=msg['content']))
                    elif msg['role'] == 'assistant':
                        langchain_messages.append(AIMessage(content=msg['content']))

                prompt = ChatPromptTemplate.from_messages(langchain_messages)
                chain = prompt | self.llm
                for chunk in chain.stream({}):
                    content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                    yield content
            except Exception as e:
                logger.error(f"星火流式API调用失败: {e}")
                yield self._fallback_chat(messages, system_prompt)
        else:
            yield self._fallback_chat(messages, system_prompt)

    def _fallback_chat(self, messages: list, system_prompt: str = None) -> str:
        """
        当API不可用（未配置、超时、网络错误）时的回退方案
        """
        return '[系统提示] 大模型暂时不可用，请稍后重试。若持续出现此提示，请检查API密钥配置或网络连接。'

    def generate_with_prompt(self, prompt_template: str, **kwargs) -> str:
        """使用模板生成内容"""
        from string import Template
        prompt = Template(prompt_template).safe_substitute(**kwargs)
        response = self.chat(
            messages=[{'role': 'user', 'content': prompt}],
            temperature=kwargs.get('temperature', 0.7),
        )
        return response

    def analyze_json_response(self, prompt_template: str, **kwargs) -> dict:
        """生成并解析JSON格式的回复"""
        response = self.generate_with_prompt(prompt_template, **kwargs)
        # 尝试从回复中提取JSON
        try:
            # 查找JSON块
            json_start = response.find('```json')
            if json_start != -1:
                json_start += 7
                json_end = response.find('```', json_start)
                if json_end != -1:
                    response = response[json_start:json_end].strip()
            # 尝试解析
            return json.loads(response)
        except (json.JSONDecodeError, ValueError):
            logger.warning(f"JSON解析失败，原始回复: {response[:200]}...")
            return {'error': '解析失败', 'raw_response': response}


# 全局单例
llm_service = LLMService()
