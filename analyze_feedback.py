#!/usr/bin/env python3
"""
真实用户反馈分析工具
利用已建立的知识库对新的用户反馈进行智能分析
"""

import sys
import json
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import defaultdict, Counter

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent / "src"))

from perspective_kb.data_helper import DataHelper
from perspective_kb.vector_db import ChromaVectorDB
from perspective_kb.utils import get_logger


class FeedbackAnalyzer:
    """用户反馈智能分析器"""
    
    def __init__(self):
        self.logger = get_logger("FeedbackAnalyzer")
        self.data_helper = DataHelper()
        self.vector_db = ChromaVectorDB()
        self.knowledge_collection = "knowledge_base"
    
    def analyze_single_feedback(self, feedback_text: str, threshold: float = 0.8) -> Dict[str, Any]:
        """分析单条用户反馈"""
        try:
            # 生成反馈向量
            feedback_vector = self.data_helper._generate_embedding(feedback_text)
            if not feedback_vector:
                return {"error": "向量化失败"}
            
            # 在知识库中搜索匹配观点
            search_results = self.vector_db.search(
                collection_name=self.knowledge_collection,
                query_vectors=[feedback_vector],
                top_k=5
            )
            
            if not search_results or not search_results[0]:
                return {"error": "未找到匹配观点"}
            
            # 处理匹配结果
            results = search_results[0]
            matched_perspectives = []
            
            for result in results:
                similarity = result.similarity
                matched_perspectives.append({
                    "perspective_id": result.metadata.get('insight_id', ''),
                    "perspective": result.metadata.get('insight', ''),
                    "aspect": result.metadata.get('aspect', ''),
                    "similarity": round(similarity, 3),
                    "confidence": "高" if similarity >= threshold else "中" if similarity >= 0.6 else "低"
                })
            
            # 分析结果
            best_match = matched_perspectives[0] if matched_perspectives else None
            
            return {
                "feedback_text": feedback_text,
                "best_match": best_match,
                "all_matches": matched_perspectives,
                "analysis": {
                    "主要观点": best_match["perspective"] if best_match else "未识别",
                    "所属维度": best_match["aspect"] if best_match else "未分类",
                    "匹配置信度": best_match["confidence"] if best_match else "无",
                    "可能观点数": len([p for p in matched_perspectives if p["similarity"] >= 0.6])
                }
            }
            
        except Exception as e:
            self.logger.error("分析单条反馈失败", error=str(e))
            return {"error": f"分析失败: {e}"}
    
    def analyze_batch_feedback(self, feedback_list: List[str]) -> Dict[str, Any]:
        """批量分析用户反馈"""
        results = []
        stats = {
            "总反馈数": len(feedback_list),
            "成功分析": 0,
            "高匹配度": 0,
            "观点分布": defaultdict(int),
            "维度分布": defaultdict(int)
        }
        
        for i, feedback in enumerate(feedback_list):
            self.logger.info(f"分析反馈 {i+1}/{len(feedback_list)}")
            
            analysis = self.analyze_single_feedback(feedback)
            results.append(analysis)
            
            if "error" not in analysis:
                stats["成功分析"] += 1
                
                best_match = analysis.get("best_match")
                if best_match:
                    if best_match["similarity"] >= 0.8:
                        stats["高匹配度"] += 1
                    
                    stats["观点分布"][best_match["perspective"]] += 1
                    stats["维度分布"][best_match["aspect"]] += 1
        
        return {
            "detailed_results": results,
            "statistics": dict(stats),
            "top_perspectives": dict(Counter(stats["观点分布"]).most_common(10)),
            "top_aspects": dict(Counter(stats["维度分布"]).most_common(10))
        }
    
    def discover_new_perspectives(self, feedback_list: List[str], threshold: float = 0.6) -> List[Dict[str, Any]]:
        """发现可能的新观点（低匹配度反馈）"""
        low_match_feedbacks = []
        
        for feedback in feedback_list:
            analysis = self.analyze_single_feedback(feedback)
            
            if "error" not in analysis:
                best_match = analysis.get("best_match")
                if best_match and best_match["similarity"] < threshold:
                    low_match_feedbacks.append({
                        "feedback": feedback,
                        "best_similarity": best_match["similarity"],
                        "closest_perspective": best_match["perspective"],
                        "suggestion": "可能是新观点" if best_match["similarity"] < 0.4 else "观点边界模糊"
                    })
        
        return sorted(low_match_feedbacks, key=lambda x: x["best_similarity"])
    
    def generate_report(self, analysis_results: Dict[str, Any], output_file: Optional[Path] = None) -> str:
        """生成分析报告"""
        stats = analysis_results["statistics"]
        
        report = f"""
📊 用户反馈智能分析报告
{'='*50}

📈 基础统计:
  • 总反馈数: {stats['总反馈数']}
  • 成功分析: {stats['成功分析']} ({stats['成功分析']/stats['总反馈数']*100:.1f}%)
  • 高匹配度: {stats['高匹配度']} ({stats['高匹配度']/stats['成功分析']*100:.1f}% if stats['成功分析'] > 0 else 0.0)

🎯 热门观点 TOP5:
"""
        
        for i, (perspective, count) in enumerate(list(analysis_results["top_perspectives"].items())[:5], 1):
            report += f"  {i}. {perspective}: {count}次\n"
        
        report += f"""
🏷️ 维度分布 TOP5:
"""
        
        for i, (aspect, count) in enumerate(list(analysis_results["top_aspects"].items())[:5], 1):
            report += f"  {i}. {aspect}: {count}次\n"
        
        if output_file:
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w', encoding='utf-8') as f:
                f.write(report)
            self.logger.info("报告已保存", file=str(output_file))
        
        return report


def main():
    """示例用法"""
    analyzer = FeedbackAnalyzer()
    
    # 示例: 分析几条模拟的真实用户反馈
    sample_feedbacks = [
        "这车空间太小了，后排坐不下",
        "外观设计很漂亮，特别是前脸",
        "油耗比较高，市区开要10个油",
        "动力很足，超车很轻松",
        "内饰做工粗糙，塑料感强",
        "噪音控制不错，很安静",
        "性价比很高，配置丰富"
    ]
    
    print("🔍 开始分析示例反馈...")
    
    # 批量分析
    results = analyzer.analyze_batch_feedback(sample_feedbacks)
    
    # 生成报告
    report = analyzer.generate_report(results, Path("data/processed/feedback_analysis_report.txt"))
    print(report)
    
    # 发现新观点
    new_perspectives = analyzer.discover_new_perspectives(sample_feedbacks)
    if new_perspectives:
        print("\n🆕 可能的新观点:")
        for item in new_perspectives[:3]:
            print(f"  • {item['feedback']} (相似度: {item['best_similarity']})")
    
    # 保存详细结果
    output_file = Path("data/processed/detailed_feedback_analysis.json")
    output_file.parent.mkdir(parents=True, exist_ok=True)
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    print(f"\n📁 详细结果已保存到: {output_file}")


if __name__ == "__main__":
    main()
