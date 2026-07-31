import os
import sys

from agent import agent




def main():
    print("Hello from code-agent!")


if __name__ == "__main__":
    print("=== Coding Agent ===\n\n")

    project_path = input("Enter project path: ").strip()
    if not os.path.exists(project_path):
        print(f"❌ Error: Path '{project_path}' does not exist.")
        sys.exit(1)

    if not os.path.isdir(project_path):
        print(f"❌ Error: '{project_path}' is a file, not a directory.")
        sys.exit(1)

    goal = input(
        """What do you want to analyze? (suggest improvements / code review / security audit / etc): """
    ).strip()

    query = f"{goal} path: {project_path}"

    print("\n🚀 Starting analysis your project...\n")
    print(f"📁 Path: {project_path}")

    try:
        result = agent(query, provider="ollama")
        print("\n" + "="*100)
        print(result)
        print("="*100)
        print("\n✅ Analysis completed! Check the 'reports/' folder for the saved report.")
    except Exception as e:
        print(f"\n❌ Error during analysis: {str(e)}")
    
