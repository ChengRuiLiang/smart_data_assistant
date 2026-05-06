from pymilvus import Collection, connections

from app.config import settings

COLLECTION_NAME = settings.milvus_collection


def connect_milvus() -> None:
    """Establish connection to Milvus server and load the collection.
    连接 Milvus 向量数据库并将集合加载到内存，加速后续查询。
    """
    connections.connect(
        alias="default",
        host=settings.milvus_host,
        port=settings.milvus_port,
    )
    try:
        col = Collection(COLLECTION_NAME)
        col.load()  # 将集合数据加载到 Milvus 内存中，提升搜索性能
    except Exception:
        pass  # 集合可能尚未创建（首次运行 init_milvus.py 之前）


def get_collection() -> Collection:
    """Get the api_docs collection. Caller must ensure connection is active.
    获取 Milvus 集合实例，调用前需确保已建立连接。
    """
    return Collection(COLLECTION_NAME)


def disconnect_milvus() -> None:
    """Disconnect from Milvus on shutdown.
    断开 Milvus 连接。
    """
    connections.disconnect("default")
