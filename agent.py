import os
import json
from dotenv import load_dotenv
from groq import Groq
from tools import tools, available_tools

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")


# ========================================================================================
#  Agent 
# ========================================================================================
def agent(user_query: str, max_iteration: int = 20):
    messages = [
        {
            "role": "system",
            "content": "You are a Senior Software Architect & Code Reviewer"
        },
        {"role": "user", "content": user_query}
    ]
    # iteration counter
    iteration = 0

    print(f"User: {user_query}\n")

    # ===== Agentic loop ======
    while iteration < max_iteration:
        iteration += 1

        response = client.chat.completions.create(
            model=model, messages=messages, tools=tools, tool_choice="auto"
        )

        # ==== tool call ====
        if response.choices[0].message.tool_calls:
            messages.append(response.choices[0].message)

            print(
                f"Iteration {iteration}: Model called {len(response.choices[0].message.tool_calls)} tool(s)"
            )

            # === Tool call from this turn ===
            for tool_call in response.choices[0].message.tool_calls:
                function_name = tool_call.function.name
                function_args = json.loads(tool_call.function.arguments)

                print(f"  → {function_name}({function_args})")

                # === Execute tool ===
                execute_tool = available_tools[function_name]
                result = execute_tool(**function_args)

                # === append tool result to conversation
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": function_name,
                        "content": result
                    }
                )

        else:
            # Final answer
            print(f"Assistant: {response.choices[0].message.content}")



user_query = "Analyze the project at /mnt/shared/Programs/PythonProjects/mcp and write a report.md with 3 improvement suggestions"
agent(user_query)