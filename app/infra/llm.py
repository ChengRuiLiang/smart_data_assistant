from functools import lru_cache

from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from app.config import settings


@lru_cache(maxsize=1)
def get_llm() -> ChatOpenAI:
    """Create a cached ChatOpenAI client (OpenAI-compatible).
    创建 LLM 对话客户端，temperature=0 确保输出稳定可复现。
    使用 lru_cache 缓存实例，避免每次调用重复创建 httpx 客户端。
    """
    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        temperature=0,
        max_retries=2,
    )


@lru_cache(maxsize=1)
def get_flash_llm() -> ChatOpenAI:
    """轻量级 LLM 客户端，用于意图分类等简单任务，降低延迟和成本。
    Flash 模型的 api_key/base_url/model 未单独配置时回退到主模型。
    """
    return ChatOpenAI(
        model=settings.llm_flash_model or settings.llm_model,
        api_key=settings.llm_flash_api_key or settings.llm_api_key,
        base_url=settings.llm_flash_base_url or settings.llm_base_url,
        temperature=0,
        max_retries=2,
    )


@lru_cache(maxsize=1)
def get_embeddings() -> OpenAIEmbeddings:
    """Create a cached OpenAI Embeddings client.
    创建文本向量化客户端，用于将文本转为 embedding 向量。
    注意：Dashscope 等第三方 API 要求发送原始文本而非 token IDs，因此禁用 tiktoken 编码。
    """
    return OpenAIEmbeddings(
        model=settings.embedding_model,
        api_key=settings.embedding_api_key or settings.llm_api_key,
        base_url=settings.embedding_base_url or settings.llm_base_url,
        tiktoken_enabled=False,
        check_embedding_ctx_length=False,
    )


