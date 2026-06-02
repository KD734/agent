#!/usr/bin/env python3
"""
智学导师 - 个性化学习多智能体系统
基于LangChain + Flask的智能教育平台
第十五届中国软件杯 A3赛题
"""
import os
import sys
from app import create_app

app = create_app()


if __name__ == '__main__':
    print("""
    ╔══════════════════════════════════════════════════════╗
    ║             智学导师 - 智能学习系统                   ║
    ║    基于大模型的个性化资源生成与学习多智能体系统       ║
    ║             第十五届中国软件杯 A3赛题                ║
    ╚══════════════════════════════════════════════════════╝
    """)

    # 确保必要的目录存在
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    os.makedirs(app.config['VECTOR_DB_PATH'], exist_ok=True)
    os.makedirs(app.config['KNOWLEDGE_BASE_DIR'], exist_ok=True)

    host = os.getenv('FLASK_HOST', '127.0.0.1')
    port = int(os.getenv('FLASK_PORT', 5000))
    debug = os.getenv('FLASK_ENV', 'development') == 'development'

    api_status = "[模拟模式] 讯飞星火API未配置" if not app.config['SPARK_API_KEY'] else "[已配置] 讯飞星火API"
    print(f" => 访问地址: http://{host}:{port}")
    print(f" => 知识库目录: {app.config['KNOWLEDGE_BASE_DIR']}")
    print(f" => 向量数据库: {app.config['VECTOR_DB_PATH']}")
    print(f" => {api_status}")
    print()

    # 预热 LLM 连接
    if app.config['SPARK_API_KEY']:
        try:
            print(" => 预热大模型连接...")
            with app.app_context():
                from app.services.llm_service import llm_service
                result = llm_service.chat(
                    messages=[{'role': 'user', 'content': '你好'}],
                    system_prompt='你是助手',
                    temperature=0.5,
                )
                if '模拟回复' not in result:
                    print(" => [OK] 大模型连接成功")
                else:
                    print(" => [FAIL] 大模型连接失败（API密钥无效）")
        except Exception as e:
            print(f" => [FAIL] 大模型预热失败: {e}")

    app.run(host=host, port=port, debug=debug, use_reloader=False)
