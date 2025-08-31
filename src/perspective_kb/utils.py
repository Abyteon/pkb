"""
工具函数模块 - 简化版本，仅保留使用的功能
"""
import logging
import time
from pathlib import Path
from typing import Callable, TypeVar
from functools import wraps

import structlog
from rich.console import Console

# 类型变量
T = TypeVar('T')

# 全局控制台实例
console = Console()


def timer(func: Callable[..., T]) -> Callable[..., T]:
    """函数执行时间装饰器"""
    @wraps(func)
    def wrapper(*args, **kwargs) -> T:
        start = time.perf_counter()
        result = func(*args, **kwargs)
        end = time.perf_counter()
        duration = end - start
        
        # 使用rich输出
        console.print(f"⏱️  [green]Function[/green] [bold]{func.__name__}[/bold] "
                     f"[yellow]executed in[/yellow] [bold]{duration:.4f}s[/bold]")
        return result
    return wrapper


def get_logger(name: str = "perspective_kb") -> structlog.BoundLogger:
    """获取简单的结构化日志记录器"""
    from .config import settings
    
    # 简化的structlog配置
    structlog.configure(
        processors=[
            structlog.stdlib.add_log_level,
            structlog.processors.TimeStamper(fmt="%H:%M:%S"),
            structlog.dev.ConsoleRenderer(colors=True)
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
    
    # 获取logger
    logger = structlog.get_logger(name)
    
    # 设置日志级别
    numeric_level = getattr(logging, settings.log_level.upper(), logging.INFO)
    
    # 配置标准库logger
    stdlib_logger = logging.getLogger()
    stdlib_logger.setLevel(numeric_level)
    
    # 清理现有处理器
    for handler in stdlib_logger.handlers[:]:
        stdlib_logger.removeHandler(handler)
    
    # 添加控制台处理器
    console_handler = logging.StreamHandler()
    console_handler.setLevel(numeric_level)
    formatter = logging.Formatter('%(message)s')
    console_handler.setFormatter(formatter)
    stdlib_logger.addHandler(console_handler)
    
    # 添加文件处理器（如果指定）
    if settings.log_file:
        settings.log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(settings.log_file, encoding='utf-8')
        file_handler.setLevel(numeric_level)
        file_formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(file_formatter)
        stdlib_logger.addHandler(file_handler)
    
    return logger


def ensure_directory(path: Path) -> Path:
    """确保目录存在"""
    path.mkdir(parents=True, exist_ok=True)
    return path