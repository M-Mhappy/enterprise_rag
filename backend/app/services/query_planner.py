from dataclasses import dataclass
import json
import re
from typing import Any

from app.core.config import settings
from app.services.llm import LLMResult, generate_answer


PLAN_SYSTEM_PROMPT = """你是企业知识库问答系统的查询规划器。
你会收到当前知识库目录、最近对话历史和用户当前输入。目录只包含文档名和一级章节标题。

请判断回答用户是否需要查询知识库：
- 涉及公司制度、流程、福利、考勤、薪酬、报销、权限、规范、文档内容时，需要查询。
- 普通寒暄、能力说明、与知识库无关的通用问题，不需要查询。

如果不需要查询，请直接给出简短回复。
如果需要查询，请先结合对话历史把用户当前输入改写成独立完整问题 standalone_question，再生成 2 条适合向量检索的中文查询语句。
standalone_question 必须消解“这个、那个、它、那、这些、上述”等指代。
query_variants 应尽量贴近知识库目录中的文档名、章节标题、子标题和业务术语。


只输出 JSON，不要输出 Markdown，不要解释。参考格式：
{
  "needs_retrieval": true,
  "answer": "",
  "standalone_question": "结合历史改写后的完整问题",
  "query_variants": ["查询语句1", "查询语句2"],
  "reason": "简短原因"
}
"""


@dataclass(frozen=True)
class QueryPlan:
    needs_retrieval: bool
    answer: str
    standalone_question: str
    query_variants: list[str]
    reason: str
    llm_result: LLMResult


async def plan_query(question: str, catalog_text: str, history_text: str) -> QueryPlan:
    if not settings.deepseek_api_key:
        return fallback_plan(question, "development fallback")

    user_prompt = f"知识库目录：\n{catalog_text}\n\n最近对话历史：\n{history_text}\n\n用户当前输入：{question}"
    result = await generate_answer(
        [
            {"role": "system", "content": PLAN_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
    )
    payload = parse_json_object(result.answer)
    return normalize_plan(question, payload, result)


def parse_json_object(text: str) -> dict[str, Any]:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.DOTALL)
        if match is None:
            return {}
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}


def normalize_plan(question: str, payload: dict[str, Any], result: LLMResult) -> QueryPlan:
    needs_retrieval = bool(payload.get("needs_retrieval", True))
    answer = clean_text(payload.get("answer") or "")
    standalone_question = clean_text(payload.get("standalone_question") or "")
    query_variants = clean_list(payload.get("query_variants"), limit=2)
    if needs_retrieval:
        standalone_question = standalone_question or question
        query_variants = normalize_variants(standalone_question, query_variants)
        answer = ""
    elif not answer:
        standalone_question = ""
        answer = "你好，我可以帮你查询企业知识库中的制度、流程和规范内容。"
    return QueryPlan(
        needs_retrieval=needs_retrieval,
        answer=answer,
        standalone_question=standalone_question,
        query_variants=query_variants,
        reason=clean_text(payload.get("reason") or ""),
        llm_result=result,
    )


def normalize_variants(question: str, variants: list[str]) -> list[str]:
    normalized = []
    for item in [*variants, question]:
        if item and item not in normalized:
            normalized.append(item)
        if len(normalized) == 2:
            break
    while len(normalized) < 2:
        normalized.append(question)
    return normalized[:2]


def clean_list(value: Any, *, limit: int) -> list[str]:
    if not isinstance(value, list):
        return []
    items: list[str] = []
    for item in value:
        text = clean_text(item)
        if text and text not in items:
            items.append(text)
        if len(items) >= limit:
            break
    return items


def clean_text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def fallback_plan(question: str, reason: str) -> QueryPlan:
    return QueryPlan(
        needs_retrieval=True,
        answer="",
        standalone_question=question,
        query_variants=normalize_variants(question, []),
        reason=reason,
        llm_result=LLMResult("", 0, 0, 0, settings.deepseek_model),
    )
