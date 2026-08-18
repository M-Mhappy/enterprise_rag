from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(PROJECT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Enterprise Copilot"
    environment: str = "development"
    debug: bool = True

    database_url: str = "postgresql+asyncpg://enterprise:enterprise_dev_password@localhost:5432/enterprise_copilot"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret_key: str = "change-me-in-local-env"
    jwt_algorithm: str = "HS256"
    jwt_expire_days: int = 7

    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_timeout_seconds: float = 60.0

    siliconflow_api_key: str = ""
    embedding_base_url: str = "https://api.siliconflow.cn/v1"
    embedding_model: str = "BAAI/bge-m3"
    embedding_dim: int = 1024
    embedding_batch_size: int = 32
    final_score_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    structure_score_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    dense_score_weight: float = Field(default=0.6, ge=0.0, le=1.0)

    milvus_lite_uri: str = "./milvus_data/enterprise_copilot.db"
    milvus_collection: str = "enterprise_copilot_chunks"
    milvus_structure_collection: str = "enterprise_copilot_structure_chunks"
    milvus_index_type: str = "HNSW"
    milvus_metric_type: str = "COSINE"

    chunk_size: int = 512
    top_k: int = 3
    dense_top_k: int = 5
    structure_top_k: int = 5
    structure_score_threshold: float = Field(default=0.5, ge=0.0, le=1.0)
    max_history_rounds: int = 3
    history_context_limit: int = 6000

    redis_prompt_ttl: int = 60
    rate_limit_per_minute: int = 20
    file_max_size_mb: int = 10
    retrieval_log_retention_days: int = 90

    upload_dir: Path = Path("./uploads")

    # 报销发票附件
    expense_attachment_max_size_mb: int = 10
    expense_attachment_max_count: int = 5
    expense_attachment_allowed_ext: str = ".jpg,.jpeg,.png,.pdf"
    expense_upload_dir: Path = Path("./uploads/expense_attachments")

    @property
    def milvus_uri(self) -> str:
        return self.milvus_lite_uri

    @field_validator("milvus_index_type", "milvus_metric_type")
    @classmethod
    def normalize_upper(cls, value: str) -> str:
        return value.upper()


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
