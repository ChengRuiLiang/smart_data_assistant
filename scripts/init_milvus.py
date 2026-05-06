"""初始化Milvus集合 — 支持BM25稀疏 + 稠密向量混合检索（Milvus 2.5+）。

用法:
    python scripts/init_milvus.py
"""

from pymilvus import (
    Collection,
    CollectionSchema,
    DataType,
    FieldSchema,
    Function,
    FunctionType,
    connections,
    utility,
)

from app.config import settings

COLLECTION_NAME = settings.milvus_collection
EMBEDDING_DIM = 1024  # text-embedding-v4 维度


def create_collection():
    """创建api_docs集合，包含稠密向量和BM25稀疏向量混合检索支持。"""
    connections.connect(
        alias="default",
        host=settings.milvus_host,
        port=settings.milvus_port,
    )

    # 定义集合字段：主键、文本（BM25源）、稠密/稀疏向量、业务元数据
    fields = [
        FieldSchema(name="id", dtype=DataType.VARCHAR, is_primary=True, max_length=64),
        FieldSchema(
            name="text",
            dtype=DataType.VARCHAR,
            max_length=4096,
            enable_analyzer=True,
        ),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=EMBEDDING_DIM),
        FieldSchema(name="sparse_embedding", dtype=DataType.SPARSE_FLOAT_VECTOR),
        FieldSchema(name="api_id", dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="api_name", dtype=DataType.VARCHAR, max_length=128),
        FieldSchema(name="category", dtype=DataType.VARCHAR, max_length=64),
    ]

    # BM25函数：text字段 → sparse_embedding（Milvus内置功能）
    bm25_function = Function(
        name="text_bm25",
        function_type=FunctionType.BM25,
        input_field_names=["text"],
        output_field_names=["sparse_embedding"],
    )

    schema = CollectionSchema(
        fields=fields,
        functions=[bm25_function],
        description="API documentation vectors for hybrid RAG routing (dense + BM25 sparse)",
    )

    # 若已存在同名集合则先删除（幂等操作）
    if utility.has_collection(COLLECTION_NAME):
        utility.drop_collection(COLLECTION_NAME)
        print(f"Dropped existing collection: {COLLECTION_NAME}")

    collection = Collection(name=COLLECTION_NAME, schema=schema)

    # 为稠密向量创建IVF_FLAT索引
    collection.create_index(
        field_name="embedding",
        index_params={"metric_type": "COSINE", "index_type": "IVF_FLAT", "params": {"nlist": 128}},
    )

    # 为BM25稀疏向量创建倒排索引
    collection.create_index(
        field_name="sparse_embedding",
        index_params={"index_type": "SPARSE_INVERTED_INDEX", "metric_type": "BM25"},
    )

    collection.load()

    print(f"Collection '{COLLECTION_NAME}' created with BM25 + dense hybrid search.")
    print(f"Fields: {[f.name for f in collection.schema.fields]}")
    print(f"Functions: {[f.name for f in collection.schema.functions]}")

    connections.disconnect("default")


if __name__ == "__main__":
    create_collection()
