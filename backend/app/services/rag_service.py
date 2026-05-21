"""
RAG 服务 - 基于 ChromaDB 的知识库检索
"""
import chromadb
from chromadb.utils import embedding_functions
from typing import List, Dict, Any, Optional
from loguru import logger
from app.core.config import settings


class RAGService:
    def __init__(self):
        try:
            self.client = chromadb.HttpClient(
                host=settings.chroma_host,
                port=settings.chroma_port,
            )
            # 使用本地嵌入模型
            self.ef = embedding_functions.SentenceTransformerEmbeddingFunction(
                model_name="BAAI/bge-small-zh-v1.5"  # 轻量中文模型，约400MB
            )
            self._ensure_collections()
            logger.info("RAG Service 初始化成功")
        except Exception as e:
            logger.warning(f"RAG Service 初始化失败（ChromaDB未启动？）: {e}")
            self.client = None

    def _ensure_collections(self):
        """确保必要的向量集合存在"""
        collections = ["interview_bible", "questions_pool", "job_info"]
        for name in collections:
            try:
                self.client.get_or_create_collection(
                    name=name,
                    embedding_function=self.ef,
                    metadata={"hnsw:space": "cosine"}
                )
            except Exception as e:
                logger.error(f"创建集合 {name} 失败: {e}")

    def search(
        self,
        query: str,
        collection_name: str = "interview_bible",
        n_results: int = 5,
        where: Optional[Dict] = None
    ) -> List[Dict[str, Any]]:
        """向量检索，返回相关文档列表"""
        if not self.client:
            return []
        try:
            collection = self.client.get_collection(
                name=collection_name,
                embedding_function=self.ef
            )
            kwargs = {"query_texts": [query], "n_results": n_results}
            if where:
                kwargs["where"] = where

            results = collection.query(**kwargs)

            docs = []
            for i, doc in enumerate(results["documents"][0]):
                docs.append({
                    "content": doc,
                    "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                    "distance": results["distances"][0][i] if results.get("distances") else 0,
                })
            return docs
        except Exception as e:
            logger.error(f"RAG检索失败: {e}")
            return []

    def add_documents(
        self,
        texts: List[str],
        metadatas: List[Dict],
        ids: List[str],
        collection_name: str = "interview_bible"
    ):
        """添加文档到知识库"""
        if not self.client:
            return
        try:
            collection = self.client.get_collection(
                name=collection_name,
                embedding_function=self.ef
            )
            collection.add(documents=texts, metadatas=metadatas, ids=ids)
            logger.info(f"成功添加 {len(texts)} 条文档到 {collection_name}")
        except Exception as e:
            logger.error(f"添加文档失败: {e}")

    def format_context(self, docs: List[Dict], max_length: int = 2000) -> str:
        """将检索结果格式化为 LLM 可用的上下文字符串"""
        if not docs:
            return ""
        context_parts = []
        total_len = 0
        for doc in docs:
            part = doc["content"]
            if total_len + len(part) > max_length:
                break
            context_parts.append(part)
            total_len += len(part)
        return "\n---\n".join(context_parts)


rag_service = RAGService()
