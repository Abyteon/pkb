# 视角知识库系统 (Perspective Knowledge Base)

一个简洁高效的向量知识库系统，专注于将视角数据和用户反馈转换为向量并存储到ChromaDB中，支持语义搜索和Windows优化。

## ✨ 功能特点

- 🗂️ **智能数据处理**: 自动解析规范视角和用户反馈数据
- 🧠 **向量化生成**: 使用Ollama嵌入模型生成高质量文本向量
- 🗄️ **向量存储**: ChromaDB向量数据库，支持高效相似度搜索
- 📊 **进度可视化**: 实时进度条显示，用户体验友好
- 🔧 **Windows优化**: 专门优化的重试机制和稳定性保障
- ⚙️ **简洁配置**: 精简的配置项，专注核心功能

## 🚀 快速开始

### 1. 环境准备

**安装依赖**
```bash
# 使用pixi（推荐）
pixi install

# 或查看依赖
cat pyproject.toml
```

**启动Ollama服务**
```bash
# macOS/Linux
ollama serve

# Windows（使用优化脚本）
./windows_ollama_config.bat
```

### 2. 配置系统

```bash
# 复制并编辑配置文件
cp env.example .env
```

**核心配置项：**
```bash
# Chroma向量数据库
PKB_CHROMA_PERSIST_DIRECTORY=./chroma_db
PKB_CHROMA_USE_SERVER=false

# Ollama服务
PKB_OLLAMA_HOST=http://127.0.0.1:11434
PKB_EMBEDDING_MODEL=mitoza/Qwen3-Embedding-0.6B:latest

# Windows优化（重试机制）
PKB_EMBEDDING_RETRY_ATTEMPTS=3
PKB_EMBEDDING_RETRY_DELAY=2.0
PKB_BATCH_DELAY=0.5

# 向量搜索
PKB_SIMILARITY_METRIC=cosine
PKB_TOP_K=5

# 日志
PKB_LOG_LEVEL=INFO
```

### 3. 数据准备

项目支持两种数据类型，放置在对应目录：

```
data/
├── canonical_perspectives/   # 规范视角数据
│   ├── 外观.json
│   ├── 动力.json
│   └── ...
└── user_feedbacks/          # 用户反馈数据
    ├── 外观.json
    ├── 动力.json
    └── ...
```

### 4. 运行处理

**完整数据处理**
```bash
# 处理所有数据（带进度条）
pixi run python process_all_data.py
```

**单独测试功能**
```bash
# 测试系统稳定性
pixi run python test_windows_embedding.py

# 测试基本功能
pixi run python -c "from perspective_kb.data_helper import DataHelper; dh = DataHelper()"
```

## 📋 数据格式

### 规范视角数据格式
```json
{
  "视角": "外观设计",
  "关键字": ["颜值", "造型", "设计感"],
  "例子": ["外观很时尚", "设计很有特色"]
}
```

### 用户反馈数据格式
```json
{
  "内容": "这车外观真的很漂亮，线条流畅",
  "视角": "外观",
  "评分": 5,
  "用户ID": "user123",
  "时间戳": "2025-01-01"
}
```

## 📊 输出结果

处理完成后生成：

```
data/processed/
├── canonical_perspectives_vectors.json  # 规范视角向量数据
└── user_feedbacks_vectors.json         # 用户反馈向量数据
```

**向量数据格式：**
```json
{
  "id": "canonical_perspectives_0",
  "vector": [0.002, -0.003, ...],        # 1024维向量
  "text_for_embedding": "视角: 外观设计...",
  "metadata": {
    "type": "canonical_perspectives",
    "视角": "外观设计",
    "关键字": "颜值, 造型, 设计感",
    "created_time": 1735123456.789,
    "model": "mitoza/Qwen3-Embedding-0.6B:latest",
    "text_length": 45
  }
}
```

## 🛠️ Windows 用户专用

**遇到Ollama不稳定？**
```bash
# 1. 使用优化启动脚本
./windows_ollama_config.bat

# 2. 问题诊断
./windows_troubleshoot.bat

# 3. 稳定性测试
pixi run python test_windows_embedding.py
```

**优化特性：**
- ✅ 自动重试机制（3次重试）
- ✅ 智能延迟控制（减少服务器压力）
- ✅ 详细错误日志（便于问题排查）
- ✅ 进度条显示（实时反馈）

## 🔧 系统架构

```
┌─────────────────┐    ┌──────────────┐    ┌─────────────────┐
│   数据文件      │───▶│ DataHelper   │───▶│  向量化处理     │
│ (JSON格式)      │    │ (数据处理器)  │    │ (Ollama模型)    │
└─────────────────┘    └──────────────┘    └─────────────────┘
                                                     │
┌─────────────────┐    ┌──────────────┐             │
│   ChromaDB      │◀───│ VectorDB     │◀────────────┘
│  (向量存储)     │    │ (数据库管理)  │
└─────────────────┘    └──────────────┘
```

**核心组件：**
- **DataHelper**: 数据加载、文本构建、向量生成
- **ChromaVectorDB**: 向量数据库操作、集合管理
- **Config**: 统一配置管理、环境变量处理

## 📦 项目结构

```
perspective_kb/
├── src/perspective_kb/           # 核心代码
│   ├── config.py                # 配置管理（精简版）
│   ├── data_helper.py           # 数据处理（带进度条）
│   ├── vector_db.py             # 向量数据库（Chroma专用）
│   └── utils.py                 # 工具函数（简化版）
├── data/                        # 数据目录
│   ├── canonical_perspectives/  # 规范视角数据
│   ├── user_feedbacks/          # 用户反馈数据
│   └── processed/               # 处理结果
├── chroma_db/                   # 向量数据库文件
├── process_all_data.py          # 主处理脚本
├── test_windows_embedding.py    # Windows测试脚本
├── windows_ollama_config.bat    # Windows优化启动
├── windows_troubleshoot.bat     # Windows问题诊断
└── env.example                  # 配置模板
```

## 🎯 使用场景

- **汽车评价分析**: 处理用户对汽车各方面的反馈
- **产品反馈整理**: 将用户反馈转换为可搜索的向量
- **知识库构建**: 建立结构化的视角知识体系
- **语义搜索**: 基于向量相似度的智能搜索

## 📈 性能特点

- **向量维度**: 1024维（Qwen3-Embedding模型）
- **相似度算法**: Cosine相似度
- **索引类型**: HNSW高精度索引
- **批处理**: 支持100条/批次
- **重试机制**: 3次重试，2秒间隔
- **Windows优化**: 0.5秒批次延迟

## ⚠️ 注意事项

1. **Ollama依赖**: 确保Ollama服务正常运行
2. **模型下载**: 首次使用会自动下载嵌入模型（约600MB）
3. **内存要求**: 建议8GB+内存，Windows用户建议16GB+
4. **数据格式**: 严格按照JSON格式要求组织数据
5. **Windows用户**: 优先使用提供的Windows优化脚本

## 🔍 故障排除

**常见问题：**

1. **Ollama连接失败**
   ```bash
   # 检查服务状态
   curl http://127.0.0.1:11434/api/tags
   
   # Windows用户运行诊断
   ./windows_troubleshoot.bat
   ```

2. **向量化失败**
   - 检查网络连接
   - 确认模型已下载
   - 查看日志详情

3. **ChromaDB错误**
   - 删除chroma_db目录重试
   - 检查磁盘空间
   - 确认目录权限

## 📄 许可证

MIT License

---

**技术支持**: 如遇问题，请检查日志输出或运行Windows诊断脚本