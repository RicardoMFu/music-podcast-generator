"""配置管理"""
import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings

load_dotenv()

BASE_DIR = Path(__file__).parent.parent


def resolve_data_dir(base_dir: Path = BASE_DIR) -> Path:
    """Resolve DATA_DIR relative to the project root when it is not absolute."""
    configured = os.getenv("DATA_DIR", "").strip()
    if not configured:
        return base_dir / "data"
    candidate = Path(configured).expanduser()
    return candidate if candidate.is_absolute() else (base_dir / candidate).resolve()


class Settings(BaseSettings):
    """全局配置"""

    # API Keys
    anthropic_api_key: str = os.getenv("ANTHROPIC_API_KEY", "")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")

    # 代理
    proxy_url: str = os.getenv("PROXY_URL", "")

    # 路径配置
    base_dir: Path = BASE_DIR
    data_dir: Path = resolve_data_dir()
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
