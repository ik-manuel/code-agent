import json
import os
import time

from dotenv import load_dotenv
from providers import call_llm, build_assistant_message
from groq import RateLimitError

from tools import available_tools, tools

load_dotenv()

groq_model = os.getenv("GROQ_MODEL")
ollama_model = os.getenv("OLLAMA_MODEL")


# ========================================================================================
#  Clears old message in agent loop to maintain context window limit
# ========================================================================================
def clear_old_tool_results(messages: list, keep_recent: int = 6) -> list:
    """
    Once there are more than `keep_recent` tool-result messages, replace the
    content of the OLDER ones with a short stub. Keeps message structure
    (so the model still knows a call happened) but drops the raw payload.
    """
    tool_indices = [
        i for i, m in enumerate(messages)
        if m.get("role") == "tool"
    ]

    # Nothing to clear yet
    if len(tool_indices) <= keep_recent:
        return messages

    # All tool-result indices except the most recent `keep_recent`
    indices_to_clear = tool_indices[:-keep_recent]

    for i in indices_to_clear:
        # Skip if already cleared (avoid re-stubbing an already-stubbed message)
        if messages[i]["content"].startswith("[cleared") or messages[i]["name"] == "list_directory":
            continue

        fn_name = messages[i].get("name", "tool")
        messages[i]["content"] = f"[cleared — {fn_name} result omitted to save context, re-call the tool if you need this again]"
        print(f"Cleared {len(indices_to_clear)} old tool results")

    return messages

# ========================================================================================
#  Agent 
# ========================================================================================
def agent(user_query: str, provider: str = "groq", model: str | None = None, max_iteration: int = 20):
    default_models = {"groq": groq_model, "ollama": ollama_model}
    model = model or default_models[provider]

    messages = [
        {
            "role": "system",
            "content": (
                "You are a Senior Software Architect & Code Reviewer. "
                "This is a small project (5-15 files). Explore efficiently: ... "
                "Read at most 10 files total before responding. "
                "\n\nIMPORTANT — output mode: if the user's request asks for a saved "
                "file or report.md, call write_report and then confirm the file path "
                "with a brief highlight. If the user's request asks for findings, "
                "suggestions, or an opinion directly, do NOT call write_report — give "
                "your complete analysis in your final text response instead."
            )
        },
        {"role": "user", "content": user_query},
    ]
    
    # iteration counter
    iteration = 0

    print_request_header(user_query, provider, model) #CLI logger

    # ===== Agentic loop ======
    while iteration < max_iteration:
        iteration += 1

        response = call_llm(provider, messages, tools, model)

        # ==== tool call ====
        if response["tool_calls"]:
            messages.append(build_assistant_message(provider, response))

            print_iteration_header(iteration, response) #CLI logger

            # === Tool call from this turn ===
            for tc in response["tool_calls"]:
                function_name = tc["name"]
                function_args = tc["arguments"]

                print_tool_call(function_name, function_args) #CLI logger

                # === Execute tool ===
                try:
                    result = available_tools[function_name](**function_args)
                except TypeError as e:
                    result = f"ERROR: Invalid arguments for '{function_name}': {e}. Check the tool's parameter list and retry with only valid parameters."
                except Exception as e:
                    result = f"ERROR: Tool '{function_name}' failed unexpectedly: {e}"

                # === append tool result to conversation
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "name": function_name,
                        "content": result
                    }
                )

                # Shrink large tool-call arguments after they've been executed
                if function_name == "write_report":
                    tc["arguments"] = {"content": "[cleared — already saved]", "project_name": function_args.get("project_name")}

                # # clear old tool results before the next request goes out
                # messages = clear_old_tool_results(messages, keep_recent=6)

        else:
            # Final answer
            return f"Assistant: {response["content"]}"







# ========================================================================================
#  CLI Output Logger
# ========================================================================================
def shorten(value, limit=100):
    if isinstance(value, str) and len(value) > limit:
        return value[:limit] + "..."
    return value


def print_request_header(user_query, provider, model):
    print(f"📩 User: {user_query}")
    print(f"🤖 Model: {provider} / {model}")
    print()


def print_iteration_header(iteration, response):
    tool_count = len(response.get("tool_calls", []))
    print(f"⏳ Iteration {iteration}  •  {tool_count} tool{'s' if tool_count != 1 else ''}")


def print_tool_call(function_name, function_args):
    tool_icons = {
        "list_directory": "📁",
        "read_file": "📄",
        "web_search": "🌐",
        "write_report": "📝",
    }
    icon = tool_icons.get(function_name, "🔧")

    print(f"  {icon} {function_name}")
    for key, value in function_args.items():
        print(f"    {key}: {shorten(value)}")