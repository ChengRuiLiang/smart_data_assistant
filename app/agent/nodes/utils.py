"""Agent 节点共享工具函数。

提供 LLM 响应的 JSON 解析能力，所有使用 LLM 的节点都可能需要此工具。
"""

import json


def parse_llm_json(content: str) -> dict:
    """从 LLM 响应文本中提取 JSON 对象。

    LLM 的 JSON 输出格式不稳定，可能包含：
    1. 纯 JSON 字符串：{"intent": "simple"}
    2. Markdown 代码块：```json\n{"intent": "simple"}\n```
    3. 通用代码块：```\n{"intent": "simple"}\n```

    按优先级依次尝试解析，全部失败时抛出 ValueError。

    Args:
        content: LLM 返回的原始文本

    Returns:
        解析后的 dict

    Raises:
        ValueError: 无法从内容中解析出 JSON
    """
    # 尝试 1：直接解析（最理想的情况）
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        pass

    # 尝试 2：从 ```json ... ``` 代码块中提取
    if "```json" in content:
        start = content.index("```json") + 7
        end = content.index("```", start)
        try:
            return json.loads(content[start:end].strip())
        except (json.JSONDecodeError, ValueError):
            pass

    # 尝试 3：从 ``` ... ``` 通用代码块中提取（跳过语言标记行）
    if "```" in content:
        start = content.index("```") + 3
        try:
            newline = content.index("\n", start)
            start = newline + 1
            end = content.index("```", start)
            return json.loads(content[start:end].strip())
        except (json.JSONDecodeError, ValueError):
            pass

    raise ValueError(f"无法从LLM响应中解析JSON: {content[:200]}")
