"""
完整的知识库入库流程
1. 规范视角知识入库 → ChromaDB
2. 用户反馈查询知识库 → 获取相关视角
3. 增强用户反馈入库 → 带查询结果的反馈入库
4. 文件输出 → 处理结果保存
"""
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

from perspective_kb.config import settings
from perspective_kb.data_helper import DataHelper
from perspective_kb.vector_db import ChromaVectorDB
from perspective_kb.utils import get_logger, ensure_directory


class KnowledgePipeline:
    """完整的知识库处理流程"""
    
    def __init__(self):
        self.logger = get_logger("KnowledgePipeline")
        self.data_helper = DataHelper()
        self.vector_db = ChromaVectorDB()
        
    def step1_load_knowledge_to_db(self) -> bool:
        """步骤1: 规范视角知识入库到ChromaDB"""
        self.logger.info("🔵 步骤1: 开始规范视角知识入库")
        
        try:
            # 加载规范视角数据
            canonical_data = self.data_helper.load_canonical_perspectives()
            if not canonical_data:
                self.logger.error("没有找到规范视角数据")
                return False
            
            self.logger.info("规范视角数据加载完成", count=len(canonical_data))
            
            # 转换为向量格式
            vector_data = self.data_helper.convert_to_vector_format(
                canonical_data, "canonical_perspectives"
            )
            
            if not vector_data:
                self.logger.error("规范视角数据向量化失败")
                return False
            
            # 创建知识库集合并插入数据
            knowledge_collection = "knowledge_base"
            self.vector_db.create_collection(knowledge_collection)
            
            # 准备插入格式（ChromaDB格式）
            ids = []
            embeddings = []
            documents = []
            metadatas = []
            
            for item in vector_data:
                ids.append(item["id"])
                embeddings.append(item["vector"])
                documents.append(item["text_for_embedding"])
                metadatas.append(item["metadata"])
            
            # 使用ChromaDB原生插入方法
            success = self.vector_db.upsert_batch(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
                collection_name=knowledge_collection
            )
            
            if success:
                self.logger.info("✅ 规范视角知识库入库成功", 
                               collection=knowledge_collection,
                               count=len(ids))
                
                # 保存向量文件
                output_file = settings.processed_dir / "knowledge_vectors.json"
                self.data_helper.save_processed_data(vector_data, output_file)
                
                return True
            else:
                self.logger.error("规范视角知识库入库失败")
                return False
                
        except Exception as e:
            self.logger.error("规范视角知识入库过程出错", error=str(e))
            return False
    
    def step2_query_and_enhance_feedback(self) -> Optional[List[Dict[str, Any]]]:
        """步骤2: 用户反馈查询知识库并增强"""
        self.logger.info("🔵 步骤2: 开始用户反馈查询增强")
        
        try:
            # 加载用户反馈数据
            feedback_data = self.data_helper.load_user_feedbacks()
            if not feedback_data:
                self.logger.error("没有找到用户反馈数据")
                return None
            
            self.logger.info("用户反馈数据加载完成", count=len(feedback_data))
            
            enhanced_feedback = []
            knowledge_collection = "knowledge_base"
            
            for i, feedback in enumerate(feedback_data):
                try:
                    # 获取反馈内容 - 使用实际的字段名
                    feedback_text = feedback.get('内容', '') or feedback.get('raw_text', '')
                    if not feedback_text:
                        continue
                    
                    # 生成反馈的向量
                    feedback_vector = self.data_helper._generate_embedding(feedback_text)
                    if not feedback_vector:
                        self.logger.warning("反馈向量化失败", index=i)
                        continue
                    
                    # 在知识库中查询相关视角
                    search_results = self.vector_db.search(
                        collection_name=knowledge_collection,
                        query_vectors=[feedback_vector],  # 需要是列表格式
                        top_k=3  # 获取最相关的3个视角
                    )
                    
                    # 构建增强的反馈数据（不重复原有字段）
                    enhanced_item = feedback.copy()
                    
                    # 添加查询到的相关视角信息
                    if search_results and len(search_results) > 0 and len(search_results[0]) > 0:
                        # search_results是List[List[SearchResult]]，取第一个查询的结果
                        results = search_results[0]
                        related_perspectives = []
                        for result in results:
                            insight_text = result.metadata.get("insight", "")
                            related_perspectives.append({
                                "insight_id": result.id,  # 直接使用SearchResult的id字段
                                "insight_text": insight_text,  # 添加文字描述
                                "similarity": round(result.similarity, 3)  # 数字类型，保留3位小数
                            })
                        
                        enhanced_item["related_perspectives"] = related_perspectives
                        
                        # 设置最佳匹配观点为双字段结构
                        if related_perspectives:
                            best_match = related_perspectives[0]
                            enhanced_item["best_match_perspective"] = {
                                "id": best_match["insight_id"],
                                "text": best_match["insight_text"]
                            }
                            enhanced_item["match_score"] = round(best_match["similarity"], 3)
                        else:
                            enhanced_item["best_match_perspective"] = {"id": "", "text": ""}
                            enhanced_item["match_score"] = 0.0
                    else:
                        enhanced_item["related_perspectives"] = []
                        enhanced_item["best_match_perspective"] = {"id": "", "text": ""}
                        enhanced_item["match_score"] = 0.0
                    
                    enhanced_feedback.append(enhanced_item)
                    
                    # 添加处理延迟
                    if i > 0 and settings.batch_delay > 0:
                        import time
                        time.sleep(settings.batch_delay)
                        
                except Exception as e:
                    self.logger.warning("处理反馈项失败", index=i, error=str(e))
                    continue
            
            self.logger.info("✅ 用户反馈查询增强完成", 
                           original_count=len(feedback_data),
                           enhanced_count=len(enhanced_feedback))
            
            return enhanced_feedback
            
        except Exception as e:
            self.logger.error("用户反馈查询增强过程出错", error=str(e))
            return None
    
    def step3_feedback_to_db(self, enhanced_feedback: List[Dict[str, Any]]) -> bool:
        """步骤3: 增强的用户反馈入库"""
        self.logger.info("🔵 步骤3: 开始增强用户反馈入库")
        
        try:
            # 转换为向量格式
            vector_data = self.data_helper.convert_to_vector_format(
                enhanced_feedback, "user_feedbacks"
            )
            
            if not vector_data:
                self.logger.error("用户反馈向量化失败")
                return False
            
            # 创建反馈集合并插入数据
            feedback_collection = "feedback_base"
            self.vector_db.create_collection(feedback_collection)
            
            # 准备插入格式（ChromaDB格式）
            ids = []
            embeddings = []
            documents = []
            metadatas = []
            
            for item in vector_data:
                ids.append(item["id"])
                embeddings.append(item["vector"])
                documents.append(item["text_for_embedding"])
                metadatas.append(item["metadata"])
            
            # 使用ChromaDB原生插入方法
            success = self.vector_db.upsert_batch(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
                collection_name=feedback_collection
            )
            
            if success:
                self.logger.info("✅ 增强用户反馈入库成功", 
                               collection=feedback_collection,
                               count=len(ids))
                return True
            else:
                self.logger.error("增强用户反馈入库失败")
                return False
                
        except Exception as e:
            self.logger.error("用户反馈入库过程出错", error=str(e))
            return False
    
    def step4_save_results(self, enhanced_feedback: List[Dict[str, Any]]) -> bool:
        """步骤4: 保存处理结果到文件"""
        self.logger.info("🔵 步骤4: 开始保存处理结果")
        
        try:
            ensure_directory(settings.processed_dir)
            
            # 保存增强的用户反馈
            enhanced_file = settings.processed_dir / "enhanced_feedback.json"
            success1 = self.data_helper.save_processed_data(enhanced_feedback, enhanced_file)
            
            # 转换为向量格式并保存
            vector_data = self.data_helper.convert_to_vector_format(
                enhanced_feedback, "user_feedbacks"
            )
            
            if vector_data:
                vector_file = settings.processed_dir / "enhanced_feedback_vectors.json"
                success2 = self.data_helper.save_processed_data(vector_data, vector_file)
            else:
                success2 = False
            
            if success1 and success2:
                self.logger.info("✅ 处理结果保存成功",
                               enhanced_file=str(enhanced_file),
                               vector_file=str(vector_file))
                return True
            else:
                self.logger.error("处理结果保存失败")
                return False
                
        except Exception as e:
            self.logger.error("保存处理结果出错", error=str(e))
            return False
    
    def run_complete_pipeline(self) -> bool:
        """运行完整的知识库处理流程"""
        self.logger.info("🚀 开始完整知识库处理流程")
        
        # 步骤1: 规范视角知识入库
        if not self.step1_load_knowledge_to_db():
            self.logger.error("❌ 步骤1失败: 规范视角知识入库失败")
            return False
        
        # 步骤2: 用户反馈查询增强
        enhanced_feedback = self.step2_query_and_enhance_feedback()
        if not enhanced_feedback:
            self.logger.error("❌ 步骤2失败: 用户反馈查询增强失败")
            return False
        
        # 步骤3: 增强反馈入库
        if not self.step3_feedback_to_db(enhanced_feedback):
            self.logger.error("❌ 步骤3失败: 增强用户反馈入库失败")
            return False
        
        # 步骤4: 保存结果
        if not self.step4_save_results(enhanced_feedback):
            self.logger.error("❌ 步骤4失败: 保存处理结果失败")
            return False
        
        # 最终统计
        collections = self.vector_db.list_collections()
        
        self.logger.info("🎉 完整知识库处理流程成功完成!",
                        collections=collections,
                        enhanced_feedback_count=len(enhanced_feedback))
        
        return True


def main() -> bool:
    """主程序入口"""
    try:
        pipeline = KnowledgePipeline()
        return pipeline.run_complete_pipeline()
    except Exception as e:
        logger = get_logger("main")
        logger.error("程序执行失败", error=str(e))
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)