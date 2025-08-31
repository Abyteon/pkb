#!/usr/bin/env python3
"""
处理真实用户反馈数据的脚本

支持的真实数据格式：
- id: 反馈ID
- feedback_text: 反馈内容
- categroly_reported: 报告的类别
- feedback_type: 反馈类型
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Any

# 添加项目路径
sys.path.append("src")

from perspective_kb.data_helper import DataHelper
from perspective_kb.vector_db import ChromaVectorDB
from perspective_kb.config import settings
from perspective_kb.utils import get_logger, ensure_directory

logger = get_logger(__name__)

class RealFeedbackProcessor:
    """真实用户反馈处理器"""
    
    def __init__(self):
        self.data_helper = DataHelper()
        self.vector_db = ChromaVectorDB()
        
    def process_real_feedback_file(self, feedback_file: Path, output_dir: Path = None) -> bool:
        """处理真实用户反馈文件
        
        Args:
            feedback_file: 真实反馈数据文件路径 
            output_dir: 输出目录，默认为 data/processed/
            
        Returns:
            处理是否成功
        """
        try:
            logger.info("🚀 开始处理真实用户反馈", file=feedback_file.name)
            
            # 设置输出目录
            if output_dir is None:
                output_dir = Path("data/processed")
            ensure_directory(output_dir)
            
            # 加载真实反馈数据
            with open(feedback_file, 'r', encoding='utf-8') as f:
                real_feedbacks = json.load(f)
            
            logger.info("✅ 数据加载完成", count=len(real_feedbacks))
            
            # 转换为向量格式
            vector_data = self.data_helper.convert_to_vector_format(
                real_feedbacks, 
                "real_user_feedbacks"
            )
            
            if not vector_data:
                logger.error("❌ 向量化失败")
                return False
                
            logger.info("✅ 向量化完成", count=len(vector_data))
            
            # 保存向量化结果
            output_file = output_dir / "real_feedback_vectors.json"
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(vector_data, f, ensure_ascii=False, indent=2)
            
            logger.info("✅ 向量化结果已保存", file=output_file)
            
            # 创建集合并插入向量数据库
            collection_name = "real_feedback_base"
            self.vector_db.create_collection(collection_name)
            
            # 准备插入数据
            ids = [item["id"] for item in vector_data]
            embeddings = [item["vector"] for item in vector_data]
            documents = [item["text_for_embedding"] for item in vector_data]
            metadatas = [item["metadata"] for item in vector_data]
            
            # 插入向量数据库
            success = self.vector_db.upsert_batch(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
                collection_name=collection_name
            )
            
            if success:
                logger.info("✅ 真实反馈数据入库成功", 
                           collection=collection_name, 
                           count=len(ids))
                return True
            else:
                logger.error("❌ 向量数据库入库失败")
                return False
                
        except Exception as e:
            logger.error("❌ 处理真实反馈数据失败", error=str(e))
            return False
    
    def query_real_feedback(self, query_text: str, collection_name: str = "real_feedback_base", top_k: int = 5):
        """查询真实反馈数据
        
        Args:
            query_text: 查询文本
            collection_name: 集合名称
            top_k: 返回结果数量
        """
        try:
            # 生成查询向量
            query_vector = self.data_helper._generate_embedding(query_text)
            if not query_vector:
                logger.error("❌ 查询文本向量化失败")
                return []
            
            # 执行搜索
            results = self.vector_db.search(
                collection_name=collection_name,
                query_vectors=[query_vector],
                top_k=top_k
            )
            
            if results and len(results) > 0:
                logger.info("✅ 查询完成", count=len(results[0]))
                return results[0]
            else:
                logger.info("📭 未找到匹配结果")
                return []
                
        except Exception as e:
            logger.error("❌ 查询失败", error=str(e))
            return []

def main():
    """主函数示例"""
    processor = RealFeedbackProcessor()
    
    # 示例：处理真实反馈文件
    # feedback_file = Path("data/real_feedbacks/user_feedback_2024.json")
    # success = processor.process_real_feedback_file(feedback_file)
    
    # 示例：查询真实反馈
    # results = processor.query_real_feedback("动力不足的问题")
    
    print("🎯 真实用户反馈处理器已就绪")
    print("\n使用方法：")
    print("1. processor.process_real_feedback_file(feedback_file_path)")
    print("2. processor.query_real_feedback(query_text)")
    print("\n真实数据格式要求：")
    print("- id: 反馈ID")
    print("- feedback_text: 反馈内容")
    print("- categroly_reported: 报告类别")
    print("- feedback_type: 反馈类型")

if __name__ == "__main__":
    main()
