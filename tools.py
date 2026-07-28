import os
from dotenv import load_dotenv
from tavily import TavilyClient
from typing import Optional
from datetime import datetime


load_dotenv()


# ========================================================================================
# TOOLS IMPLEMENTATION
# ========================================================================================

# ====== Web Search Tool ======
def web_search(self, query: str) -> str:
    try:
        client = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))

        response = client.search(
            query=query,
            max_results=3,
            search_depth="basic",
            include_answer=True,    # Tavily generates a direct answer
        )

        output = f'Search results for "{query}":\n\n'

        # Include Tavily's direct answer if available
        if response.get("answer"):
            output += f"Quick Answer: {response['answer']}\n\n"

        # Include top results
        for i, result in enumerate(response.get("results", []), 1):
            output += f"{i}. {result.get('title', 'No title')}\n"
            output += f"   URL: {result.get('url', '')}\n"
            output += f"   {result.get('content', '')[:300]}\n\n"

        return output.strip() if output.strip() else f"No results found for {query}"
        
    except Exception as e:
        return f"Search failed: {str(e)}"



# ====== SAFETY CONSTRAINTS =======
BLOCKED_PATHS = ['.env', '.git', 'node_modules', '__pycache__', '.venv', 'venv', 'vendor', 'public', 'storage', 'config', 'bootstrap']
MAX_FILE_SIZE_KB = 50
ALLOWED_EXTENSIONS = ['.py', '.php', '.js', '.ts', '.md', '.css', '.json', '.yaml', '.txt']

# helper function
def is_path_blocked(path: str) -> bool:
    """Check if path contains any blocked keywords."""
    path_lower = path.lower()
    return any(blocked in path_lower for blocked in BLOCKED_PATHS)

def is_allowed_extension(file_path: str) -> bool:
    """Check if file has allowed extension."""
    return any(file_path.lower().endswith(ext) for ext in ALLOWED_EXTENSIONS)

def get_file_size_kb(file_path: str) -> float:
    """Return file size in KB."""
    try:
        return os.path.getsize(file_path) / 1024
    except Exception:
        return 0

    
# ====== List File Directory Tool ======
def list_directory(folder_path: str) -> str:
    try:
        abs_path = os.path.abspath(folder_path)
        if not os.path.exists(abs_path):
            return f"Error: Path '{abs_path}' does not exist."
        
        if not os.path.isdir(abs_path):
            return f"Error: '{abs_path}' is not a directory."
        
        structure = []
        structure.append(f"Projects Root: {abs_path}\n")
        
        for root, dirs, files in os.walk(abs_path):
            # Skip blocked directories
            dirs[:] = [d for d in dirs if not is_path_blocked(d)]

            level = root.replace(abs_path, '').count(os.sep)
            indent = ' ' * 4 * level
            relative_root = os.path.relpath(root, abs_path)

            if relative_root == '.':
                structure.append("📁 .")
            else:
                structure.append(f"{indent}📁 {os.path.basename(root)}")

            # Show files (limited depth for cleanliness)
            if level <= 4:  # Limit depth to avoid huge output
                for file in sorted(files):
                    file_path = os.path.join(root, file)
                    if is_allowed_extension(file_path) and not is_path_blocked(file):
                        structure.append(f"{indent}    📄 {file} → FULL PATH: {os.path.join(root, file)}")

        return "\n".join(structure[:300]) # Limit total lines
    
    except Exception as e:
        return f"Directory listing error: {str(e)}"


# ====== Read file Tool ======
def read_file(file_path: str) -> str:
    try:
        abs_path = os.path.abspath(file_path)

        # Safety checks
        if is_path_blocked(abs_path):
            return "Access denied: Path contains blocked keyword."
        
        if not os.path.exists(abs_path):
            return f"Error: File '{abs_path}' does not exist."
        
        if not os.path.isfile(abs_path):
            return f"Error: '{abs_path}' is not a file."
        
        if not is_allowed_extension(abs_path):
            return f"Error: file type not allowed. Allowed: {ALLOWED_EXTENSIONS}"
        
        size_kb = get_file_size_kb(abs_path)
        if size_kb > MAX_FILE_SIZE_KB:
            return f"Error: File too large ({size_kb:.1f} KB) . Maximum allowed: {MAX_FILE_SIZE_KB} KB."
        
        with open(abs_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()

        rel_path = os.path.relpath(abs_path, start=os.getcwd())
        return f"--- File: {rel_path} ---\n\n{content}"
    
    except Exception as e:
        return f"Failed to read file: {str(e)}"


# ====== Write Report Tool ======
def write_report(content: str, project_name: Optional[str] = None) -> str:
    try:
        # Create reports directory if it doesn't exist
        reports_dir = os.path.join(os.getcwd(), "reports")
        os.makedirs(reports_dir, exist_ok=True)

        # Generate filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        safe_name = project_name.replace(" ", "_").lower() if project_name else "project"
        filename = f"analysis_{safe_name}_{timestamp}.md"
        filepath = os.path.join(reports_dir, filename)

        # Add metadata header to every report
        header = "# Project Analysis Report\n\n"
        header += f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        header += f"**Project:** {project_name or 'Unknown'}\n\n---\n\n"

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(header + content)

        return f"✅ Report successfully saved to: {filepath}"
    
    except Exception as e:
        return f"Failed to write report: {str(e)}"



# ====== Function Registry =======
available_tools = {
    "web_search": web_search,
    "list_directory": list_directory,
    "read_file": read_file,
    "write_report": write_report
}


# ========================================================================================
# TOOLS DEFINATION
# ========================================================================================

tools = [
    {
        "type": "function",
        "function": {
            "name": "web_search",
            "description": "Search the internet for current information, best practices, documentation, trends, or any topic that requires up-to-date knowledge.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query string optimised for web search"
                    }
                }
            },
            "required": ["query"]
        }
    },
    {
        "type": "function",
        "function": {
            "name": "list_directory",
            "description": "Safely lists the directory structure of a project. Respects blocked paths and only show allowed file types.",
            "parameters": {
                "type": "object",
                "properties": {
                    "folder_path": {
                        "type": "string",
                        "description": "project directory paths"
                    }
                }
            },
            "required": ["folder_path"]
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file",
            "description": "Reads the content of a single file with strict safety checks. Only allowed extensions, size limit, and allowed paths are permitted",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "absolute path of file to read"
                    }
                }
            },
            "required": ["file_path"]
        }
    },
    {
        "type": "function",
        "function": {
            "name": "write_report",
            "description": "Saves the final analysis report as a timestamped markdown file in the 'reports' folder.",
            "parameters": {
                "type": "object",
                "properties": {
                    "content": {
                        "type": "string",
                        "description": "Full markdown content of the analysis report"
                    },
                    "project_name": {
                        "type": "string",
                        "description": "Optional project name for the report filename"
                    }
                }
            },
            "required": ["content"]
        }
    }
]

