"""
数据处理模块,将文件转换为可插入向量数据库的数据
"""

import json
import time
from pathlib import Path
from typing import List, Dict, Any, Optional

import ollama
from tqdm import tqdm

from .config import settings
from .utils import get_logger


class DataHelper:
    """数据处理助手"""

    def __init__(self):
        """初始化数据处理助手"""
        self.logger = get_logger("DataHelper")

        # 配置Ollama客户端
        self.ollama_client = ollama.Client(host=settings.ollama_host)
        self.embedding_model = settings.embedding_model

        self.logger.info(
            "数据处理助手初始化完成",
            ollama_host=settings.ollama_host,
            embedding_model=self.embedding_model,
        )

    def load_canonical_perspectives(self) -> List[Dict[str, Any]]:
        """加载规范观点数据"""
        data_dir = Path("data/canonical_perspectives")
        all_data = []

        for json_file in data_dir.glob("*.json"):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    file_data = json.load(f)
                    if isinstance(file_data, list):
                        all_data.extend(file_data)
                    else:
                        all_data.append(file_data)

                self.logger.debug("加载文件", file=json_file.name, count=len(file_data))

            except Exception as e:
                self.logger.error("加载文件失败", file=json_file.name, error=str(e))

        self.logger.info("规范视角数据加载完成", total_count=len(all_data))
        return all_data

    def load_user_feedbacks(self) -> List[Dict[str, Any]]:
        """加载用户反馈数据"""
        data_dir = Path("data/user_feedbacks")
        all_data = []

        for json_file in data_dir.glob("*.json"):
            try:
                with open(json_file, "r", encoding="utf-8") as f:
                    file_data = json.load(f)
                    if isinstance(file_data, list):
                        all_data.extend(file_data)
                    else:
                        all_data.append(file_data)

                self.logger.debug("加载文件", file=json_file.name, count=len(file_data))

            except Exception as e:
                self.logger.error("加载文件失败", file=json_file.name, error=str(e))

        self.logger.info("用户反馈数据加载完成", total_count=len(all_data))
        return all_data

    def _build_canonical_perspective_text(self, item: Dict[str, Any]) -> str:
        """构建规范观点的向量化文本

        采用层次化语义组织：
        1. 核心观点（智能去重维度信息）
        2. 用户原始表达
        3. 关键词标签
        4. 详细描述
        """
        aspect = item.get("aspect", "")
        insight = item.get("insight", "")
        description = item.get("description", "")
        keywords = item.get("keywords", [])
        examples = item.get("examples", [])

        # 确保数据类型一致性
        keywords_list = keywords if isinstance(keywords, list) else []
        examples_list = examples if isinstance(examples, list) else []

        # 构建层次化文本
        text_layers = []

        # Layer 1: 核心观点（处理维度重复）
        core_insight = insight if aspect in insight else f"{aspect} {insight}"
        text_layers.append(core_insight)

        # Layer 2: 用户原始表达（最真实的语义）
        if examples_list:
            text_layers.append(" ".join(examples_list))

        # Layer 3: 关键词标签（语义增强）
        if keywords_list:
            text_layers.append(" ".join(keywords_list))

        # Layer 4: 完整描述（详细上下文）
        if description:
            text_layers.append(description)

        return "\n".join(filter(None, text_layers))  # 过滤空字符串

    def _build_feedback_text(self, item: Dict[str, Any]) -> str:
        """构建用户反馈的向量化文本

        优化策略：
        1. 原始用户表达优先（最高权重）
        2. 去除格式噪音，突出语义内容
        3. 智能去重，避免信息冗余
        4. 根据是否有匹配信息选择不同策略
        """
        best_match = item.get("best_match_perspective", "")

        # 检查是否为增强后的反馈（有匹配信息）
        has_match_info = bool(best_match)

        if has_match_info:
            return self._build_enhanced_feedback_text(item)
        else:
            return self._build_raw_feedback_text(item)

    def _build_raw_feedback_text(self, item: Dict[str, Any]) -> str:
        """构建原始反馈文本（用于首次匹配）"""
        content = item.get("raw_text", "")
        summary = item.get("summary", "")

        text_layers = []

        # Layer 1: 用户原始表达（核心语义）
        if content:
            text_layers.append(content)

        # Layer 2: 非重复摘要（语义补充）
        if (
            summary
            and summary != content
            and not self._is_content_similar(content, summary)
        ):
            text_layers.append(summary)

        return "\n".join(text_layers)

    def _build_enhanced_feedback_text(self, item: Dict[str, Any]) -> str:
        """构建增强反馈文本（包含匹配信息）"""
        content = item.get("raw_text", "")
        summary = item.get("summary", "")
        best_match = item.get("best_match_perspective", {})

        text_layers = [content] if content else []

        # 添加非重复摘要
        if summary and summary != content:
            text_layers.append(summary)

        # 添加匹配观点的文字描述（提供语义上下文）
        if isinstance(best_match, dict):
            match_text = best_match.get("text", "")
            if match_text:
                # 直接使用观点文字，去除格式噪音
                text_layers.append(match_text)

        return "\n".join(text_layers)

    def _is_content_similar(
        self, content1: str, content2: str, threshold: float = 0.7
    ) -> bool:
        """简单的内容相似度检查"""
        if not content1 or not content2:
            return False

        # 简单的字符重叠率检查
        set1 = set(content1)
        set2 = set(content2)

        if len(set1) == 0 or len(set2) == 0:
            return False

        overlap = len(set1.intersection(set2))
        union = len(set1.union(set2))

        return overlap / union > threshold

    def _get_sentiment_description(self, sentiment: str) -> str:
        """将情感标签转换为自然语言描述"""
        sentiment_map = {
            "positive": "满意评价",
            "negative": "不满意见",
            "neutral": "中性反馈",
        }
        return sentiment_map.get(sentiment, "")

    def _extract_related_keywords(
        self, related_perspectives: List[Dict[str, Any]]
    ) -> List[str]:
        """从相关观点中提取关键词列表"""
        keywords_list = []

        if not isinstance(related_perspectives, list):
            return keywords_list

        # 只取前2个最相关的观点
        for perspective_info in related_perspectives[:2]:
            if isinstance(perspective_info, dict):
                keywords = perspective_info.get("keywords", [])
                if keywords:
                    # 处理不同的数据格式
                    if isinstance(keywords, list):
                        keywords_str = ", ".join(keywords)
                    else:
                        keywords_str = str(keywords)
                    keywords_list.append(keywords_str)

        return keywords_list

    def _generate_embedding(self, text: str) -> Optional[List[float]]:
        """生成文本的嵌入向量，带重试机制"""
        if not text or not text.strip():
            return None

        for attempt in range(settings.embedding_retry_attempts):
            try:
                response = self.ollama_client.embed(
                    model=self.embedding_model, input=text
                )

                embedding = response["embeddings"][0]
                self.logger.debug(
                    "向量化成功",
                    text_length=len(text),
                    vector_dim=len(embedding),
                    attempt=attempt + 1,
                )
                return embedding

            except Exception as e:
                if attempt < settings.embedding_retry_attempts - 1:
                    self.logger.warning(
                        "向量化失败，准备重试",
                        attempt=attempt + 1,
                        max_attempts=settings.embedding_retry_attempts,
                        error=str(e),
                        text_preview=text[:50],
                    )
                    time.sleep(settings.embedding_retry_delay)
                else:
                    self.logger.error(
                        "向量化最终失败",
                        attempts=settings.embedding_retry_attempts,
                        error=str(e),
                        text_preview=text[:100],
                    )
        return None

    def convert_to_vector_format(
        self, data: List[Dict[str, Any]], data_type: str
    ) -> List[Dict[str, Any]]:
        """将数据转换为向量数据库格式，支持Windows优化和进度条"""

        # 定义数据类型处理器
        processors = {
            "canonical_perspectives": {
                "text_builder": self._build_canonical_perspective_text,
                "id_field": "insight_id",
                "metadata_fields": [
                    "aspect",
                    "insight",
                    "sentiment",
                    "description",
                    "examples",
                    "keywords",
                    "status",
                ],
            },
            "user_feedbacks": {
                "text_builder": self._build_feedback_text,
                "id_field": "fb_id",
                "metadata_fields": [
                    "fb_id",
                    "raw_text",
                    "summary",
                    "channel",
                    "product",
                    "language",
                    "best_match_perspective",
                    "match_score",
                ],
            },
        }

        processor = processors.get(data_type)
        if not processor:
            raise ValueError(f"不支持的数据类型: {data_type}")

        results = []
        total_items = len(data)

        # 使用进度条显示处理进度
        with tqdm(
            total=total_items,
            desc=f"处理{data_type}数据",
            unit="项",
            bar_format="{l_bar}{bar}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}, {rate_fmt}]",
            colour="green",
        ) as pbar:
            for i, item in enumerate(data):
                try:
                    # 生成文本
                    text = processor["text_builder"](item)
                    if not text or not text.strip():
                        self.logger.warning(
                            "跳过空文本项",
                            item_id=item.get(processor["id_field"], f"{data_type}_{i}"),
                        )
                        pbar.update(1)
                        continue

                    # 生成嵌入向量
                    embedding = self._generate_embedding(text)
                    if not embedding:
                        self.logger.warning(
                            "跳过向量化失败的项",
                            item_id=item.get(processor["id_field"], f"{data_type}_{i}"),
                        )
                        pbar.update(1)
                        continue

                    # Windows优化：添加批次间延迟，减少Ollama压力
                    if i > 0 and settings.batch_delay > 0:
                        time.sleep(settings.batch_delay)

                    # 构建元数据，处理列表类型
                    metadata = {"type": data_type}

                    # 处理字段，确保ChromaDB兼容性
                    for field in processor["metadata_fields"]:
                        value = item.get(field, "")

                        if isinstance(value, list):
                            # 对于列表字段，使用JSON序列化存储（保持结构化）
                            import json

                            metadata[field] = (
                                json.dumps(value, ensure_ascii=False) if value else "[]"
                            )
                        elif isinstance(value, dict):
                            # 对于字典字段（如双字段结构），使用JSON序列化存储
                            import json

                            metadata[field] = json.dumps(value, ensure_ascii=False)
                        else:
                            metadata[field] = str(value) if value is not None else ""

                    metadata.update(
                        {
                            "created_time": time.time(),
                            "model": self.embedding_model,
                            "text_length": len(text),
                        }
                    )

                    # 创建向量数据项
                    vector_item = {
                        "id": str(item.get(processor["id_field"], f"{data_type}_{i}")),
                        "vector": embedding,
                        "text_for_embedding": text,
                        "metadata": metadata,
                    }

                    results.append(vector_item)
                    pbar.update(1)

                except Exception as e:
                    self.logger.error("处理项目失败", index=i, error=str(e))
                    pbar.update(1)
                    continue

        self.logger.info(
            "数据转换完成", input_count=total_items, output_count=len(results)
        )

        return results

    def save_processed_data(
        self, data: List[Dict[str, Any]], output_file: Path
    ) -> bool:
        """保存处理后的数据"""
        try:
            output_file.parent.mkdir(parents=True, exist_ok=True)

            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            self.logger.info("数据保存成功", file=str(output_file), count=len(data))
            return True

        except Exception as e:
            self.logger.error("数据保存失败", file=str(output_file), error=str(e))
            return False
