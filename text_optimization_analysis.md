# 向量化文本优化方案分析

## 🎯 目标
提高向量检索的准确性和语义匹配效果

## 📊 当前问题分析

### 1. 信息权重不均衡
- **当前**: 所有信息平铺，缺乏重点
- **问题**: 核心语义可能被稀释

### 2. 语义噪音
- **当前**: 包含格式标签（"维度："、"观点："等）
- **问题**: 标签占用向量空间，影响语义表示

### 3. 信息冗余
- **当前**: 同样的语义信息重复表达
- **问题**: 降低向量表示效率

## 🚀 优化方案

### 方案A: 语义分层组织
```
[核心观点] 空间宽敞 [维度] 空间 [情感] 正面
[描述] 用户对车内空间表示满意，座椅舒适、储物充足
[例子] 空间很大坐着舒服 后排腿部空间宽敞 储物空间足够用
[关键词] 空间大 宽敞 舒适 座椅舒适
```

### 方案B: 自然语言组织
```
关于空间的正面观点：空间宽敞。用户对车内空间表示满意，座椅舒适、储物充足。
典型评价：空间很大坐着舒服，后排腿部空间宽敞，储物空间足够用。
相关词汇：空间大、宽敞、舒适、座椅舒适。
```

### 方案C: 核心信息前置
```
空间宽敞：正面评价。用户对车内空间表示满意，座椅舒适、储物充足。
用户原话：空间很大坐着舒服 | 后排腿部空间宽敞 | 储物空间足够用
关键词：空间大 宽敞 舒适 座椅舒适
```

### 方案D: 语义增强组织 (保留维度上下文)
```
空间宽敞 车内空间满意 座椅舒适 储物充足
空间很大坐着舒服 后排腿部空间宽敞 储物空间足够用
空间大 宽敞 舒适 座椅舒适
用户对车内空间表示满意，座椅舒适、储物充足
```

### 方案E: 维度增强组织 (推荐)
```
车辆空间 空间宽敞 车内空间满意 座椅舒适 储物充足
空间很大坐着舒服 后排腿部空间宽敞 储物空间足够用
空间大 宽敞 舒适 座椅舒适 空间相关
用户对车内空间表示满意，座椅舒适、储物充足
```

## 📈 推荐方案：方案D（语义增强组织）

### 优势分析
1. **语义密度高**: 核心词汇前置，权重更大
2. **自然分组**: 按语义相似度分组
3. **无格式噪音**: 去除标签，纯语义内容
4. **层次递进**: 从核心到详细，符合认知习惯

### 实现方式
```python
def _build_canonical_perspective_text(self, item: Dict[str, Any]) -> str:
    insight = item.get('insight', '')
    description = item.get('description', '')
    keywords = item.get('keywords', [])
    examples = item.get('examples', [])
    
    # 第一层：核心观点和关键描述词
    core_terms = [insight]
    if description:
        # 提取描述中的核心词汇
        desc_keywords = self._extract_key_phrases(description)
        core_terms.extend(desc_keywords)
    
    # 第二层：用户原始表达
    user_expressions = examples if isinstance(examples, list) else []
    
    # 第三层：关键词补充
    keywords_list = keywords if isinstance(keywords, list) else []
    
    # 第四层：完整描述
    full_description = description
    
    # 组合文本
    text_parts = []
    if core_terms:
        text_parts.append(" ".join(core_terms))
    if user_expressions:
        text_parts.append(" ".join(user_expressions))
    if keywords_list:
        text_parts.append(" ".join(keywords_list))
    if full_description:
        text_parts.append(full_description)
    
    return "\n".join(text_parts)
```

## 🎪 A/B测试建议

建议同时生成两个版本：
1. 当前结构化版本（作为baseline）
2. 语义增强版本（作为优化版本）

通过检索准确率对比验证效果。
