import httpx2 as httpx
from openai import OpenAI
from app.config import LLM_BASE_URL, LLM_API_KEY, LLM_MODEL

client = OpenAI(
    base_url=LLM_BASE_URL,
    api_key=LLM_API_KEY,
    timeout=httpx.Timeout(60.0, connect=5.0),  # подключиться за 5 с, ответ ждать до 60 с
    max_retries=0,
)
def chat(messages: list[dict], json_schema: dict | None = None) -> str:
    kwargs = {}
    if json_schema:
        kwargs["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "result", "schema": json_schema},
        }
    resp = client.chat.completions.create(
        model=LLM_MODEL,
        messages=messages,
        temperature=0,
        **kwargs,
    )
    return resp.choices[0].message.content
