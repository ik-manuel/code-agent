import json
import os
import time

from dotenv import load_dotenv
from groq import Groq, RateLimitError

from tools import available_tools, tools

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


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
def agent(user_query: str, max_iteration: int = 20):
    messages = [
        {
            "role": "system",
            "content": (
                "You are a Senior Software Architect & Code Reviewer. "
                "This is a small project (5-15 files). Explore efficiently: "
                "start with list_directory, then prioritize README and entry-point "
                "files (main.py, index.js, app entry points) before diving into "
                "supporting modules. Read at most 10 files total before writing "
                "your report — do not re-read a file you've already read. "
                "After successfully calling write_report, do not repeat the full "
                "report content in your final response — confirm the file path "
                "and give a 1-2 sentence highlight of the most important finding."
            )
        },
        {"role": "user", "content": user_query},
    ]
    
    # iteration counter
    iteration = 0

    print(f"User: {user_query}\n")

    # ===== Agentic loop ======
    while iteration < max_iteration:
        iteration += 1

        # response = client.chat.completions.create(
        #     model=model, messages=messages, tools=tools, tool_choice="auto"
        # )
        try:
            response = client.chat.completions.create(
                model=model, messages=messages, tools=tools, tool_choice="auto"
            )
        except RateLimitError as e:
            wait_time = 5  # or parse from e.message if you want to be precise
            print(f"Rate limited, waiting {wait_time}s and retrying...")
            time.sleep(wait_time)
            response = client.chat.completions.create(
                model=model, messages=messages, tools=tools, tool_choice="auto"
            )

        # ==== tool call ====
        if response.choices[0].message.tool_calls:
            # messages.append(response.choices[0].message) # pydantic groq s
            messages.append({
                "role": "assistant",
                "content": response.choices[0].message.content,
                "tool_calls": response.choices[0].message.tool_calls,
            })

            print(
                f"Iteration {iteration}: Model called {len(response.choices[0].message.tool_calls)} tool(s)"
            )

            # === Tool call from this turn ===
            for tool_call in response.choices[0].message.tool_calls:
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)

                print(f"  → {function_name}({function_args})")

                # === Execute tool ===
                try:
                    execute_tool = available_tools[function_name]
                    result = execute_tool(**function_args)
                except TypeError as e:
                    result = f"ERROR: Invalid arguments for '{function_name}': {e}. Check the tool's parameter list and retry with only valid parameters."
                except Exception as e:
                    result = f"ERROR: Tool '{function_name}' failed unexpectedly: {e}"

                # === append tool result to conversation
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": function_name,
                        "content": result
                    }
                )

                # Shrink large tool-call arguments after they've been executed
                if function_name == "write_report":
                    tool_call.function.arguments = json.dumps({
                        "content": "[cleared — full report already written to disk]",
                        "project_name": function_args.get("project_name"),
                    })

                # # clear old tool results before the next request goes out
                # messages = clear_old_tool_results(messages, keep_recent=6)

        else:
            # Final answer
            return f"Assistant: {response.choices[0].message.content}"



user_query = "Analyze the project at /mnt/shared/Programs/PythonProjects/mcp and write a report.md with 3 improvement suggestions"
result = agent(user_query)
print(result)