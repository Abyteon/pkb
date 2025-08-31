#!/usr/bin/env python3
"""
用户反馈分析API
提供简单的接口用于集成到其他系统
"""

import sys
from pathlib import Path
from typing import Dict, Any, List

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from perspective_kb.data_helper import DataHelper
from perspective_kb.vector_db import ChromaVectorDB
from perspective_kb.utils import get_logger


class FeedbackAPI:
    """用户反馈分析API"""
    
    def __init__(self):
        self.logger = get_logger("FeedbackAPI")
        self.data_helper = DataHelper()
        self.vector_db = ChromaVectorDB()
        self.knowledge_collection = "knowledge_base"
        self.logger.info("反馈分析API初始化完成")
    
    def classify_feedback(self, feedback_text: str) -> Dict[str, Any]:
        """
        对单条用户反馈进行分类
        
        Args:
            feedback_text: 用户反馈文本
            
        Returns:
            {
                "perspective_id": "SPACE_001",
                "perspective": "空间宽敞", 
                "aspect": "空间",
                "confidence": 0.95,
                "status": "success"
            }
        """
        try:
            # 向量化
            feedback_vector = self.data_helper._generate_embedding(feedback_text)
            if not feedback_vector:
                return {"status": "error", "message": "文本向量化失败"}
            
            # 搜索匹配
            search_results = self.vector_db.search(
                collection_name=self.knowledge_collection,
                query_vectors=[feedback_vector],
                top_k=1
            )
            
            if not search_results or not search_results[0]:
                return {"status": "error", "message": "未找到匹配观点"}
            
            # 返回最佳匹配
            best_result = search_results[0][0]
            
            return {
                "status": "success",
                "perspective_id": best_result.metadata.get('insight_id', ''),
                "perspective": best_result.metadata.get('insight', ''),
                "aspect": best_result.metadata.get('aspect', ''),
                "confidence": round(best_result.similarity, 3),
                "feedback_text": feedback_text
            }
            
        except Exception as e:
            self.logger.error("反馈分类失败", error=str(e))
            return {"status": "error", "message": f"分类失败: {e}"}
    
    def get_similar_perspectives(self, feedback_text: str, top_k: int = 3) -> Dict[str, Any]:
        """
        获取相似观点列表
        
        Args:
            feedback_text: 用户反馈文本
            top_k: 返回的相似观点数量
            
        Returns:
            {
                "status": "success",
                "perspectives": [
                    {"perspective_id": "...", "perspective": "...", "confidence": 0.95},
                    ...
                ]
            }
        """
        try:
            feedback_vector = self.data_helper._generate_embedding(feedback_text)
            if not feedback_vector:
                return {"status": "error", "message": "文本向量化失败"}
            
            search_results = self.vector_db.search(
                collection_name=self.knowledge_collection,
                query_vectors=[feedback_vector],
                top_k=top_k
            )
            
            if not search_results or not search_results[0]:
                return {"status": "error", "message": "未找到匹配观点"}
            
            perspectives = []
            for result in search_results[0]:
                perspectives.append({
                    "perspective_id": result.metadata.get('insight_id', ''),
                    "perspective": result.metadata.get('insight', ''),
                    "aspect": result.metadata.get('aspect', ''),
                    "confidence": round(result.similarity, 3)
                })
            
            return {
                "status": "success",
                "feedback_text": feedback_text,
                "perspectives": perspectives
            }
            
        except Exception as e:
            self.logger.error("获取相似观点失败", error=str(e))
            return {"status": "error", "message": f"获取失败: {e}"}
    
    def batch_classify(self, feedback_list: List[str]) -> List[Dict[str, Any]]:
        """
        批量分类用户反馈
        
        Args:
            feedback_list: 用户反馈文本列表
            
        Returns:
            [{"status": "success", "perspective_id": "...", ...}, ...]
        """
        results = []
        for feedback in feedback_list:
            result = self.classify_feedback(feedback)
            results.append(result)
        
        return results
    
    def get_perspective_info(self, perspective_id: str) -> Dict[str, Any]:
        """
        根据观点ID获取详细信息
        
        Args:
            perspective_id: 观点ID (如 "SPACE_001")
            
        Returns:
            观点的详细信息
        """
        try:
            # 这里可以通过metadata查询具体观点信息
            # 暂时返回基础信息
            return {
                "status": "success", 
                "message": "此功能需要实现基于metadata的精确查询"
            }
        except Exception as e:
            return {"status": "error", "message": f"查询失败: {e}"}


# 使用示例
def demo_usage():
    """API使用示例"""
    api = FeedbackAPI()
    
    # 示例1: 单条反馈分类
    feedback = "这车空间太小了，后排坐不下"
    result = api.classify_feedback(feedback)
    print("📱 单条反馈分类:")
    print(f"  反馈: {feedback}")
    print(f"  结果: {result}")
    print()
    
    # 示例2: 获取相似观点
    similar_result = api.get_similar_perspectives(feedback, top_k=3)
    print("🔍 相似观点查询:")
    print(f"  反馈: {feedback}")
    if similar_result["status"] == "success":
        for i, p in enumerate(similar_result["perspectives"], 1):
            print(f"  {i}. {p['perspective']} (置信度: {p['confidence']})")
    print()
    
    # 示例3: 批量分类
    batch_feedbacks = [
        "外观很漂亮",
        "油耗太高了", 
        "动力不错"
    ]
    batch_results = api.batch_classify(batch_feedbacks)
    print("📊 批量分类:")
    for feedback, result in zip(batch_feedbacks, batch_results):
        if result["status"] == "success":
            print(f"  {feedback} → {result['perspective']} ({result['confidence']})")


if __name__ == "__main__":
    demo_usage()
