"""
向量数据库模块
"""

import time
from typing import List, Dict, Any, Optional
from pathlib import Path
from dataclasses import dataclass

import chromadb

from .config import settings
from .utils import get_logger


class VectorDBError(Exception):
    """向量数据库操作异常"""

    pass


@dataclass
class SearchResult:
    """搜索结果数据类"""

    id: str
    document: Optional[str]
    metadata: Dict[str, Any]
    distance: float
    score: float

    def __post_init__(self):
        """后处理：确保分数在合理范围内"""
        self.score = max(0.0, min(1.0, self.score))

    @property
    def similarity(self) -> float:
        """相似度别名，更直观的命名"""
        return self.score

    def get_metadata(self, key: str, default: Any = None) -> Any:
        """安全获取元数据字段"""
        return self.metadata.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式，便于序列化"""
        return {
            "id": self.id,
            "document": self.document,
            "metadata": self.metadata,
            "distance": self.distance,
            "score": self.score,
        }


class ChromaVectorDB:
    """Chroma向量数据库管理器"""

    def __init__(
        self,
        persist_directory: Optional[str] = None,
        host: Optional[str] = None,
        port: Optional[int] = None,
        use_server: bool = False,
    ):
        """初始化Chroma向量数据库"""
        self.persist_directory = persist_directory or settings.chroma_persist_directory
        self.host = host or settings.chroma_host
        self.port = port or settings.chroma_port
        self.use_server = use_server or settings.chroma_use_server
        self.client = None
        self.logger = get_logger("ChromaVectorDB")

        # 自动连接数据库
        self.connect()

    def connect(self) -> bool:
        """连接到Chroma数据库"""
        try:
            if self.use_server:
                self.client = chromadb.HttpClient(host=self.host, port=self.port)
                self.logger.info("Chroma服务器连接成功", host=self.host, port=self.port)
            else:
                Path(self.persist_directory).mkdir(parents=True, exist_ok=True)
                self.client = chromadb.PersistentClient(path=self.persist_directory)
                self.logger.info(
                    "Chroma本地数据库连接成功", persist_directory=self.persist_directory
                )

            # 测试连接
            self.client.list_collections()
            return True

        except Exception as e:
            self.logger.error("Chroma数据库连接失败", error=str(e))
            raise VectorDBError(f"无法连接到Chroma数据库: {e}")

    def __enter__(self):
        """上下文管理器入口"""
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """上下文管理器出口"""
        self.close()

    def close(self) -> None:
        """关闭连接"""
        self.client = None
        self.logger.info("数据库连接已关闭")

    def _get_index_metadata(self, collection_name: str) -> Dict[str, Any]:
        """获取HNSW索引配置"""
        metadata = {
            "hnsw:space": settings.similarity_metric,
            "description": f"观点知识库集合 - {collection_name}",
            "hnsw:M": 32,  # 更多连接数，提高精确度
        }

        self.logger.info(
            "使用HNSW索引配置",
            collection_name=collection_name,
            M=32,
            space=settings.similarity_metric,
        )

        return metadata

    def create_collection(
        self, collection_name: str, force_recreate: bool = False, **kwargs
    ) -> bool:
        """创建集合"""
        try:
            # 检查集合是否已存在
            existing_collections = [col.name for col in self.client.list_collections()]

            if collection_name in existing_collections:
                if force_recreate:
                    self.client.delete_collection(collection_name)
                    self.logger.info("删除现有集合", collection_name=collection_name)
                else:
                    self.logger.info("集合已存在", collection_name=collection_name)
                    return True

            # 获取高精确度索引配置
            metadata = self._get_index_metadata(collection_name)

            self.client.create_collection(name=collection_name, metadata=metadata)
            self.logger.info("集合创建成功", collection_name=collection_name)
            return True

        except Exception as e:
            self.logger.error(
                "创建集合失败", collection_name=collection_name, error=str(e)
            )
            raise VectorDBError(f"创建集合 {collection_name} 失败: {e}")

    def upsert(
        self,
        entities: List[Dict[str, Any]],
        collection_name: str,
        batch_size: Optional[int] = None,
    ) -> bool:
        """批量插入或更新数据"""
        if not entities:
            self.logger.warning("没有数据需要插入")
            return True

        batch_size = batch_size or settings.batch_size

        try:
            collection = self.client.get_collection(collection_name)
            total_batches = (len(entities) + batch_size - 1) // batch_size
            successful_inserts = 0

            # 分批处理
            for i in range(0, len(entities), batch_size):
                batch = entities[i : i + batch_size]

                try:
                    # 准备Chroma格式的数据
                    ids = [str(item["id"]) for item in batch]
                    embeddings = [item["vector"] for item in batch]
                    documents = [item["text_for_embedding"] for item in batch]
                    metadatas = [item["metadata"] for item in batch]

                    # 插入数据
                    collection.upsert(
                        ids=ids,
                        embeddings=embeddings,
                        documents=documents,
                        metadatas=metadatas,
                    )

                    successful_inserts += len(batch)

                except Exception as batch_error:
                    self.logger.error(
                        "批次数据插入失败",
                        collection_name=collection_name,
                        batch_num=i // batch_size + 1,
                        error=str(batch_error),
                    )
                    continue

            self.logger.info(
                "数据插入完成",
                collection_name=collection_name,
                total_entities=len(entities),
                successful_inserts=successful_inserts,
                total_batches=total_batches,
            )

            return successful_inserts > 0

        except Exception as e:
            self.logger.error(
                "数据插入失败", collection_name=collection_name, error=str(e)
            )
            raise VectorDBError(f"插入数据到集合 {collection_name} 失败: {e}")

    def upsert_batch(
        self,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
        collection_name: str,
    ) -> bool:
        """批量插入向量数据到ChromaDB集合（原生格式）"""
        try:
            collection = self.client.get_collection(collection_name)

            # 使用ChromaDB原生upsert方法
            collection.upsert(
                ids=ids, embeddings=embeddings, documents=documents, metadatas=metadatas
            )

            self.logger.info(
                "批量数据插入成功", collection_name=collection_name, count=len(ids)
            )
            return True

        except Exception as e:
            self.logger.error(
                "批量数据插入失败", collection_name=collection_name, error=str(e)
            )
            return False

    def search(
        self,
        collection_name: str,
        query_vectors: List[List[float]],
        top_k: Optional[int] = None,
        filter_expr: Optional[str] = None,
    ) -> List[List[SearchResult]]:
        """向量相似性搜索"""
        top_k = top_k or settings.top_k

        try:
            collection = self.client.get_collection(collection_name)

            # 执行搜索
            results = collection.query(
                query_embeddings=query_vectors,
                n_results=top_k,
                where=filter_expr,
                include=["metadatas", "documents", "distances"],
            )

            # 处理搜索结果
            processed_results = []
            for query_idx, query_result in enumerate(results["ids"]):
                query_processed = []

                for result_idx, result_id in enumerate(query_result):
                    if result_id is None:
                        continue

                    distance = results["distances"][query_idx][result_idx]
                    metadata = results["metadatas"][query_idx][result_idx] or {}
                    document = (
                        results["documents"][query_idx][result_idx]
                        if results["documents"]
                        else None
                    )

                    # 计算标准化相似度分数
                    if settings.similarity_metric == "cosine":
                        normalized_score = 1 - (distance / 2)
                    elif settings.similarity_metric == "l2":
                        normalized_score = 1 / (1 + distance)
                    else:
                        normalized_score = max(0, min(1, 1 - distance))

                    search_result = SearchResult(
                        id=str(result_id),
                        document=document,
                        metadata=metadata,
                        distance=distance,
                        score=normalized_score,
                    )
                    query_processed.append(search_result)

                # 按相似度分数排序（降序）
                query_processed.sort(key=lambda x: x.score, reverse=True)
                processed_results.append(query_processed)

            self.logger.debug(
                "搜索完成",
                collection_name=collection_name,
                query_count=len(query_vectors),
                top_k=top_k,
            )

            return processed_results

        except Exception as e:
            self.logger.error("搜索失败", collection_name=collection_name, error=str(e))
            raise VectorDBError(f"在集合 {collection_name} 中搜索失败: {e}")

    def list_collections(self) -> List[str]:
        """列出所有集合"""
        try:
            if not self.client:
                return []
            collections = self.client.list_collections()
            return [col.name for col in collections]
        except Exception as e:
            self.logger.error("列出集合失败", error=str(e))
            return []

    def get_collection_info(self, collection_name: str) -> Dict[str, Any]:
        """获取集合信息"""
        try:
            collection = self.client.get_collection(collection_name)
            count = collection.count()

            return {"name": collection_name, "row_count": count, "status": "active"}

        except Exception as e:
            self.logger.error(
                "获取集合信息失败", collection_name=collection_name, error=str(e)
            )
            return {"name": collection_name, "row_count": 0, "status": "error"}

    def drop_collection(self, collection_name: str) -> bool:
        """删除集合"""
        try:
            self.client.delete_collection(collection_name)
            self.logger.info("集合删除成功", collection_name=collection_name)
            return True
        except Exception as e:
            self.logger.error(
                "删除集合失败", collection_name=collection_name, error=str(e)
            )
            raise VectorDBError(f"删除集合 {collection_name} 失败: {e}")


def get_vector_db() -> ChromaVectorDB:
    """工厂函数：创建向量数据库实例"""
    try:
        db_instance = ChromaVectorDB()
        return db_instance
    except Exception as e:
        logger = get_logger("VectorDBFactory")
        logger.error("创建向量数据库实例失败", error=str(e))
        raise VectorDBError(f"创建向量数据库实例失败: {e}")


def create_chroma_db(
    persist_directory: Optional[str] = None,
    host: Optional[str] = None,
    port: Optional[int] = None,
    use_server: bool = False,
) -> ChromaVectorDB:
    """创建Chroma向量数据库实例"""
    db = ChromaVectorDB(persist_directory, host, port, use_server)
    db.connect()
    return db

