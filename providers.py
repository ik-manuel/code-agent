import os
import json

from dotenv import load_dotenv
from groq import Groq
import ollama

load_dotenv()

groq = Groq(api_key=os.getenv("GROQ_API_KEY"))

# ========================================================================================
#  LLM Call - Provider, messages, tools, and model
# ========================================================================================
def call_llm(provider: str, messages: list, tools: list, model: str) -> dict:
    if provider == "groq":
        return _call_groq(messages, tools, model)
    elif provider == "ollama":
        return _call_ollama(messages, tools, model)
    else:
        raise ValueError(f"Unknown provider: {provider}")


# Groq chat
def _call_groq(messages: list, tools: list, model: str) -> dict:
    response = groq.chat.completions.create(
        model=model, messages=messages, tools=tools, tool_choice="auto"
    )
    msg = response.choices[0].message

    tool_calls = []
    if msg.tool_calls:
        for tc in msg.tool_calls:
            tool_calls.append({
                "id": tc.id,
                "name": tc.function.name,
                "arguments": json.loads(tc.function.arguments),
            })

    return {"content": msg.content, "tool_calls": tool_calls}


# Ollama chat
def _call_ollama(messages: list, tools: list, model: str) -> dict:
    response = ollama.chat(model=model, messages=messages, tools=tools)
    msg = response["message"]

    tool_calls = []
    for tc in msg.get("tool_calls") or []:
        tool_calls.append({
            "id": tc.get("id", ""),  # Ollama may not always provide tool id
            "name": tc["function"]["name"],
            "arguments": tc["function"]["arguments"],
        })

    return {"content": msg.get("content"), "tool_calls": tool_calls}



# ========================================================================================
#  Provider agent Assistant Normalizer
# ========================================================================================
def _build_assistant_message_groq(result: dict) -> dict:
    return {
        "role": "assistant",
        "content": result["content"],
        "tool_calls": [
            {
                "id": tc["id"],
                "type": "function",
                "function": {
                    "name": tc["name"],
                    "arguments": json.dumps(tc["arguments"]),
                },
            }
            for tc in result["tool_calls"]
        ],
    }

def _build_assistant_message_ollama(result: dict) -> dict:
    return {
        "role": "assistant",
        "content": result["content"],
        "tool_calls": [
            {
                "function": {
                    "name": tc["name"],
                    "arguments": tc["arguments"],  # Ollama wants a dict, not a JSON string
                }
            }
            for tc in result["tool_calls"]
        ],
    }

def build_assistant_message(provider: str, result: dict) -> dict:
    if provider == "groq":
        return _build_assistant_message_groq(result)
    elif provider == "ollama":
        return _build_assistant_message_ollama(result)
    raise ValueError(f"Unknown provider: {provider}")


# Groq API call with retry
# try:
#     response = client.chat.completions.create(
#         model=model, messages=messages, tools=tools, tool_choice="auto"
#     )
# except RateLimitError as e:
#     wait_time = 5  # or parse from e.message if you want to be precise
#     print(f"Rate limited, waiting {wait_time}s and retrying...")
#     time.sleep(wait_time)
#     response = client.chat.completions.create(
#         model=model, messages=messages, tools=tools, tool_choice="auto"
#     )