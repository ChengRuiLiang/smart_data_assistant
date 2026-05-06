from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application configuration loaded from environment variables / .env file.
    应用配置类，自动从环境变量和 .env 文件加载配置。
    """

    # ── 应用基础配置 ──
    app_name: str = "Smart Data Assistant"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    debug: bool = False

    # ── MySQL（系统数据）──
    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = ""
    mysql_database: str = "smart_data_assistant"

    # ── Redis（缓存）──
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    redis_password: str = ""

    # ── Milvus（向量数据库）──
    milvus_host: str = "localhost"
    milvus_port: int = 19530
    milvus_collection: str = "api_docs"
    milvus_user: str = "root"
    milvus_password: str = "root"

    # ── 安全 ──
    # API Key 认证，为空时不启用认证（仅限开发环境）
    api_key: str = ""
    # CORS 允许的来源，逗号分隔；默认 "*" 仅限开发环境
    cors_origins: str = "*"

    # ── LLM 主模型（兼容 OpenAI 接口）──
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"
    llm_model: str = "gpt-4o"

    # ── Flash 模型（意图分类等简单任务）──
    llm_flash_api_key: str = ""
    llm_flash_base_url: str = ""
    llm_flash_model: str = ""

    # ── Embedding 模型 ──
    embedding_api_key: str = ""
    embedding_base_url: str = ""
    embedding_model: str = "text-embedding-v4"

    @property
    def mysql_url(self) -> str:
        """构建 MySQL 异步连接 URL（aiomysql 驱动）"""
        return (
            f"mysql+aiomysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}"
            "?charset=utf8mb4"
        )

    @property
    def redis_url(self) -> str:
        """构建 Redis 连接 URL"""
        auth = f":{self.redis_password}@" if self.redis_password else ""  # 有密码才拼认证信息
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "allow"}


settings = Settings()
