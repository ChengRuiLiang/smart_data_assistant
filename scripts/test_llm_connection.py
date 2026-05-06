"""测试三个 LLM 模型的连接是否正常。"""

import asyncio

from app.infra.llm import get_embeddings, get_flash_llm, get_llm


async def test_main_llm():
    """测试主模型连接"""
    llm = get_llm()
    model = llm.model_name
    base = llm.openai_api_base
    print(f"[主模型] model={model}, base_url={base}")

    resp = await llm.ainvoke("你好，请用一句话介绍自己。")
    content = resp.content if hasattr(resp, "content") else str(resp)
    print(f"  [OK] 响应: {content[:100]}")
    return True


async def test_flash_llm():
    """测试 Flash 模型连接"""
    llm = get_flash_llm()
    model = llm.model_name
    base = llm.openai_api_base
    print(f"[Flash]  model={model}, base_url={base}")

    resp = await llm.ainvoke("你好，请用一句话介绍自己。")
    content = resp.content if hasattr(resp, "content") else str(resp)
    print(f"  [OK] 响应: {content[:100]}")
    return True


async def test_embedding():
    """测试 Embedding 模型连接"""
    emb = get_embeddings()
    model = emb.model
    base = emb.openai_api_base
    print(f"[Embed] model={model}, base_url={base}")

    result = await emb.aembed_query("你好，测试连接。")
    dims = len(result)
    print(f"  [OK] 向量维度: {dims}")
    return True


async def main():
    print("=" * 50)
    print("LLM 连接测试")
    print("=" * 50)

    results = {}
    for name, func in [
        ("主模型", test_main_llm),
        ("Flash", test_flash_llm),
        ("Embedding", test_embedding),
    ]:
        try:
            await func()
            results[name] = "[OK] 通过"
        except Exception as e:
            results[name] = f"[FAIL]: {e}"

    print("\n" + "=" * 50)
    for name, status in results.items():
        print(f"  {name}: {status}")
    print("=" * 50)

    if all("[OK]" in v for v in results.values()):
        print("\n全部连接正常。")
    else:
        print("\n部分模型连接失败，请检查 .env 配置。")


if __name__ == "__main__":
    asyncio.run(main())
