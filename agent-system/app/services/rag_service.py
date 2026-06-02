"""
RAG服务模块 - 向量检索增强生成
支持文档解析、分块、向量化、语义检索
"""
import os
import json
import logging
from typing import List, Dict, Optional
from flask import current_app

from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_community.document_loaders import TextLoader

logger = logging.getLogger(__name__)


class RAGService:
    """RAG检索增强生成服务"""

    def __init__(self, app=None):
        self._embeddings = None
        self._vector_store = None
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=500,
            chunk_overlap=100,
            separators=["\n\n", "\n", "。", "；", "，", " ", ""],
            length_function=len,
        )
        if app:
            self.init_app(app)

    def init_app(self, app):
        """初始化"""
        model_name = app.config.get('EMBEDDING_MODEL', 'BAAI/bge-small-zh-v1.5')
        try:
            self._embeddings = HuggingFaceEmbeddings(
                model_name=model_name,
                model_kwargs={'device': 'cpu'},
                encode_kwargs={'normalize_embeddings': True},
            )
            logger.info(f"嵌入模型加载成功: {model_name}")
        except Exception as e:
            logger.warning(f"嵌入模型加载失败({e})，使用fallback模式")
            self._embeddings = None

        # 加载已有向量库
        vector_db_path = app.config.get('VECTOR_DB_PATH')
        if self._embeddings and os.path.exists(os.path.join(vector_db_path, 'index.faiss')):
            try:
                self._vector_store = FAISS.load_local(
                    vector_db_path,
                    self._embeddings,
                    allow_dangerous_deserialization=True,
                )
                logger.info("向量库加载成功")
            except Exception as e:
                logger.warning(f"向量库加载失败: {e}")
                self._vector_store = None

    @property
    def embeddings(self):
        if self._embeddings is None:
            from flask import current_app
            self.init_app(current_app)
        return self._embeddings

    def load_document(self, file_path: str) -> List[Dict]:
        """
        加载文档并返回文本块

        Args:
            file_path: 文件路径

        Returns:
            文本块列表 [{"text": "...", "metadata": {...}}]
        """
        ext = os.path.splitext(file_path)[1].lower()
        texts = []

        try:
            if ext == '.txt':
                with open(file_path, 'r', encoding='utf-8') as f:
                    texts.append({'text': f.read(), 'metadata': {'source': file_path}})

            elif ext == '.md':
                with open(file_path, 'r', encoding='utf-8') as f:
                    texts.append({'text': f.read(), 'metadata': {'source': file_path}})

            elif ext == '.docx':
                from docx import Document
                doc = Document(file_path)
                full_text = '\n'.join([p.text for p in doc.paragraphs if p.text.strip()])
                texts.append({'text': full_text, 'metadata': {'source': file_path}})

            elif ext == '.pdf':
                import pdfplumber
                with pdfplumber.open(file_path) as pdf:
                    full_text = '\n'.join([page.extract_text() or '' for page in pdf.pages])
                texts.append({'text': full_text, 'metadata': {'source': file_path}})

            else:
                logger.warning(f"不支持的文件类型: {ext}")
                return []
        except Exception as e:
            logger.error(f"文档加载失败 {file_path}: {e}")
            return []

        return texts

    def index_document(self, file_path: str) -> int:
        """
        索引单个文档到向量库

        Args:
            file_path: 文档路径

        Returns:
            分块数量
        """
        if not self.embeddings:
            logger.warning("嵌入模型未就绪，无法索引")
            return 0

        # 加载文档
        docs = self.load_document(file_path)
        if not docs:
            return 0

        # 文本分块
        chunks = []
        for doc in docs:
            split_texts = self._text_splitter.split_text(doc['text'])
            for i, chunk in enumerate(split_texts):
                chunks.append({
                    'text': chunk,
                    'metadata': {**doc['metadata'], 'chunk_index': i}
                })

        if not chunks:
            return 0

        # 构建LangChain文档
        from langchain_core.documents import Document as LCDocument
        lc_docs = [
            LCDocument(page_content=chunk['text'], metadata=chunk['metadata'])
            for chunk in chunks
        ]

        # 添加到向量库
        if self._vector_store is None:
            self._vector_store = FAISS.from_documents(lc_docs, self.embeddings)
        else:
            self._vector_store.add_documents(lc_docs)

        # 持久化
        self._persist()

        return len(chunks)

    def index_knowledge_base(self, kb_dir: str) -> Dict[str, int]:
        """
        批量索引知识库目录

        Args:
            kb_dir: 知识库目录路径

        Returns:
            {filename: chunk_count}
        """
        results = {}
        supported_exts = {'.txt', '.md', '.docx', '.pdf'}

        for root, dirs, files in os.walk(kb_dir):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in supported_exts:
                    file_path = os.path.join(root, file)
                    try:
                        chunk_count = self.index_document(file_path)
                        results[file] = chunk_count
                        logger.info(f"索引完成: {file} -> {chunk_count} chunks")
                    except Exception as e:
                        logger.error(f"索引失败 {file}: {e}")
                        results[file] = 0

        return results

    def search(self, query: str, k: int = 5, score_threshold: float = 0.3) -> List[Dict]:
        """
        语义搜索

        Args:
            query: 查询文本
            k: 返回结果数
            score_threshold: 相关性阈值

        Returns:
            相关文档片段列表
        """
        if not self._vector_store or not self.embeddings:
            logger.warning("向量库未就绪，返回空结果")
            return []

        try:
            docs_with_scores = self._vector_store.similarity_search_with_relevance_scores(
                query, k=k
            )
            results = []
            for doc, score in docs_with_scores:
                if score >= score_threshold:
                    results.append({
                        'content': doc.page_content,
                        'metadata': doc.metadata,
                        'relevance_score': round(score, 4),
                    })
            return results
        except Exception as e:
            logger.error(f"搜索失败: {e}")
            return []

    def query_with_context(self, query: str, k: int = 3) -> tuple:
        """
        查询并返回上下文和检索结果

        Returns:
            (context_text, search_results)
        """
        results = self.search(query, k=k)
        context = '\n\n'.join([r['content'] for r in results])
        return context, results

    def _persist(self):
        """持久化向量库"""
        if self._vector_store:
            from flask import current_app
            path = current_app.config.get('VECTOR_DB_PATH')
            os.makedirs(path, exist_ok=True)
            self._vector_store.save_local(path)
            logger.info(f"向量库已持久化到 {path}")


# 全局单例
rag_service = RAGService()
