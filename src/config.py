"""配置管理"""
import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()


class Settings(BaseSettings):
    """全局配置"""

    # API Keys
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")

    # 代理
    proxy_url: str = os.getenv("PROXY_URL", "")

    # 路径配置
    base_dir: Path = Path(__file__).parent.parent
    data_dir: Path = base_dir / "data"
    raw_dir: Path = data_dir / "raw"
    taste_dir: Path = data_dir / "taste"
    episodes_dir: Path = data_dir / "episodes"
    cache_dir: Path = data_dir / "cache"

    # Gradio配置
    gradio_port: int = int(os.getenv("GRADIO_PORT", "7860"))
    gradio_share: bool = os.getenv("GRADIO_SHARE", "False").lower() == "true"

    # 公开演示保护
    app_access_token: str = os.getenv("APP_ACCESS_TOKEN", "")
    demo_readonly: bool = os.getenv("DEMO_READONLY", "False").lower() == "true"

    # 爬虫配置
    request_delay: float = 2.0  # 请求间隔（秒）
    max_retries: int = 3

    class Config:
        env_file = ".env"


settings = Settings()


def ensure_dirs():
    """确保数据目录存在"""
    for d in [settings.raw_dir, settings.taste_dir, settings.episodes_dir, settings.cache_dir]:
        d.mkdir(parents=True, exist_ok=True)


ensure_dirs()
