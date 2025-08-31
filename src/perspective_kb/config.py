"""
精简的配置管理模块 - 仅保留实际使用的配置项
"""
from pathlib import Path
from typing import Optional
from enum import Enum

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class LogLevel(str, Enum):
    """日志级别枚举"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Settings(BaseSettings):
    """
    精简的应用配置类 - 仅保留实际使用的配置项
    """
    
    # ============ Chroma向量数据库配置 ============
    chroma_persist_directory: str = Field(
        default="chroma_db", 
        description="Chroma持久化目录"
    )
    chroma_host: str = Field(default="localhost", description="Chroma服务器地址")
    chroma_port: int = Field(default=8000, description="Chroma服务器端口", ge=1, le=65535)
    chroma_use_server: bool = Field(default=False, description="是否使用Chroma服务器模式")
    
    # ============ Ollama配置 ============
    ollama_host: str = Field(default="http://127.0.0.1:11434", description="Ollama服务地址")
    embedding_model: str = Field(
        default="mitoza/Qwen3-Embedding-0.6B:latest",
        description="嵌入模型名称"
    )
    
    # Windows优化配置
    embedding_retry_attempts: int = Field(default=3, description="Embedding重试次数", ge=1, le=10)
    embedding_retry_delay: float = Field(default=2.0, description="重试间隔(秒)", ge=0.1, le=10.0)
    batch_delay: float = Field(default=0.5, description="批次间延迟(秒)", ge=0.0, le=5.0)
    
    # ============ 向量搜索配置 ============
    similarity_metric: str = Field(default="cosine", description="相似度度量方式")
    top_k: int = Field(default=5, description="检索返回结果数量", ge=1, le=100)
    batch_size: int = Field(default=100, description="批处理大小", ge=1, le=1000)
    
    # ============ 数据路径配置 ============
    canonical_perspectives_dir: Path = Field(
        default=Path("data/canonical_perspectives"), 
        description="标准视角数据目录"
    )
    user_feedbacks_dir: Path = Field(
        default=Path("data/user_feedbacks"), 
        description="用户反馈数据目录"
    )
    processed_dir: Path = Field(
        default=Path("data/processed"), 
        description="处理后数据目录"
    )
    
    # ============ 日志配置 ============
    log_level: LogLevel = Field(default=LogLevel.INFO, description="日志级别")
    log_file: Optional[Path] = Field(default=None, description="日志文件路径，None为控制台输出")
    
    # ============ 模型配置 ============
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_prefix="PKB_",
        extra="forbid"
    )
    
    @field_validator("canonical_perspectives_dir", "user_feedbacks_dir", 
                    "processed_dir", mode="before")
    @classmethod
    def validate_paths(cls, v):
        """验证和标准化路径"""
        if isinstance(v, str):
            v = Path(v)
        return v.resolve()
    
    def get_database_uri(self) -> str:
        """获取数据库连接URI"""
        if self.chroma_use_server:
            return f"http://{self.chroma_host}:{self.chroma_port}"
        else:
            return self.chroma_persist_directory
    
    def ensure_directories(self) -> None:
        """确保所有必需的目录存在"""
        directories = [
            self.canonical_perspectives_dir,
            self.user_feedbacks_dir,
            self.processed_dir,
            Path(self.chroma_persist_directory)
        ]
            
        if self.log_file:
            directories.append(self.log_file.parent)
            
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)


# 全局配置实例
settings = Settings()

# 确保目录存在
settings.ensure_directories()
