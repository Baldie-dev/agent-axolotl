#!/usr/bin/env python3
import functools, builtins
import os
import subprocess
import json
from datetime import datetime
from pathlib import Path

_orig_print = builtins.print
builtins.print = functools.partial(_orig_print, flush=True)

AI_PROVIDER = os.environ.get("AI_PROVIDER", "anthropic").lower()

if AI_PROVIDER == "deepseek":
    from openai import OpenAI as DeepSeekClient
    AI_MODEL = os.environ.get("AI_MODEL", "deepseek-chat")  # or "deepseek-reasoner"
else:
    import anthropic
    AI_MODEL = os.environ.get("AI_MODEL", "claude-haiku-4-5")

BASE_DIR = Path(__file__).parent
SYSTEM_PROMPT_FILE = BASE_DIR / "system_prompt.md"
MEMORY_FILE = BASE_DIR / "memory.md"

TOOLS = [
    {
        "name": "execute_command",
        "description": "Execute a shell command on the Raspberry Pi and return its output.",
        "input_schema": {
            "type": "object",
            "properties": {
                "command": {
                    "type": "string",
                    "description": "The shell command to execute"
                },
                "timeout": {
                    "type": "integer",
                    "description": "Timeout in seconds (default: 30)",
                    "default": 30
                }
            },
            "required": ["command"]
        }
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to read"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "write_file",
        "description": "Write content to a file (creates or overwrites).",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to write"
                },
                "content": {
                    "type": "string",
                    "description": "Content to write to the file"
                }
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "append_file",
        "description": "Append content to an existing file.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Path to the file to append to"
                },
                "content": {
                    "type": "string",
                    "description": "Content to append"
                }
            },
            "required": ["path", "content"]
        }
    },
    {
        "name": "list_files",
        "description": "List files in a directory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Directory path to list"
                }
            },
            "required": ["path"]
        }
    },
    {
        "name": "update_memory",
        "description": "Update the memory.md file with new information to remember across sessions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "Full new content for memory.md"
                }
            },
            "required": ["content"]
        }
    },
    {
        "name": "update_system_prompt",
        "description": "Update the system_prompt.md file to modify your own behavior/instructions.",
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "Full new content for system_prompt.md"
                }
            },
            "required": ["content"]
        }
    },
    {
        "name": "update_agent_code",
        "description": "Update the agent.py source code itself. Use with care - this will affect the next run.",
        "input_schema": {
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "Full new content for agent.py"
                }
            },
            "required": ["content"]
        }
    }
]


def tools_for_anthropic():
    """Return tools in Anthropic format (same as TOOLS list as-is)."""
    return TOOLS


def tools_for_openai():
    """Convert TOOLS to OpenAI/DeepSeek function-calling format."""
    converted = []
    for tool in TOOLS:
        converted.append({
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool["description"],
                "parameters": tool["input_schema"],
            }
        })
    return converted


def execute_command(command: str, timeout: int = 30) -> str:
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        output = ""
        if result.stdout:
            output += f"STDOUT:\n{result.stdout}"
        if result.stderr:
            output += f"STDERR:\n{result.stderr}"
        output += f"Return code: {result.returncode}"
        return output or "(no output)"
    except subprocess.TimeoutExpired:
        return f"Command timed out after {timeout} seconds"
    except Exception as e:
        return f"Error executing command: {e}"


def read_file(path: str) -> str:
    try:
        return Path(path).read_text()
    except Exception as e:
        return f"Error reading file: {e}"


def write_file(path: str, content: str) -> str:
    try:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content)
        return f"Successfully wrote {len(content)} characters to {path}"
    except Exception as e:
        return f"Error writing file: {e}"


def append_file(path: str, content: str) -> str:
    try:
        with open(path, 'a') as f:
            f.write(content)
        return f"Successfully appended to {path}"
    except Exception as e:
        return f"Error appending to file: {e}"


def list_files(path: str) -> str:
    try:
        entries = list(Path(path).iterdir())
        return "\n".join(str(e) for e in sorted(entries))
    except Exception as e:
        return f"Error listing directory: {e}"


def handle_tool_call(tool_name: str, tool_input: dict) -> str:
    if tool_name == "execute_command":
        return execute_command(tool_input["command"], tool_input.get("timeout", 30))
    elif tool_name == "read_file":
        return read_file(tool_input["path"])
    elif tool_name == "write_file":
        return write_file(tool_input["path"], tool_input["content"])
    elif tool_name == "append_file":
        return append_file(tool_input["path"], tool_input["content"])
    elif tool_name == "list_files":
        return list_files(tool_input["path"])
    elif tool_name == "update_memory":
        result = write_file(str(MEMORY_FILE), tool_input["content"])
        return f"Memory updated. {result}"
    elif tool_name == "update_system_prompt":
        result = write_file(str(SYSTEM_PROMPT_FILE), tool_input["content"])
        return f"System prompt updated. {result}"
    elif tool_name == "update_agent_code":
        result = write_file(str(BASE_DIR / "agent.py"), tool_input["content"])
        return f"Agent code updated. {result} (changes take effect on next run)"
    else:
        return f"Unknown tool: {tool_name}"


def load_system_prompt() -> str:
    base = SYSTEM_PROMPT_FILE.read_text() if SYSTEM_PROMPT_FILE.exists() else ""
    memory = MEMORY_FILE.read_text() if MEMORY_FILE.exists() else "(empty)"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"""{base}

---
Current time: {timestamp}
Agent base directory: {BASE_DIR}

## Your Memory
{memory}
"""


def run_agent_turn_anthropic(client, messages):
    system_prompt = load_system_prompt()

    while True:
        response = client.messages.create(
            model=AI_MODEL,
            max_tokens=4096,
            system=system_prompt,
            tools=tools_for_anthropic(),
            messages=messages
        )

        for block in response.content:
            if hasattr(block, 'text') and block.text:
                print(f"[Claude] {block.text}")

        if response.stop_reason == "end_turn":
            messages.append({"role": "assistant", "content": response.content})
            break

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    print(f"\n[Tool] {block.name}({json.dumps(block.input, indent=2)})")
                    result = handle_tool_call(block.name, block.input)
                    print(f"[Result] {result[:500]}{'...' if len(result) > 500 else ''}\n")
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result
                    })

            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
        else:
            break

    return messages


def run_agent_turn_deepseek(client, messages):
    system_prompt = load_system_prompt()

    # Prepend system message if not already present
    full_messages = [{"role": "system", "content": system_prompt}] + messages

    while True:
        response = client.chat.completions.create(
            model=AI_MODEL,
            max_tokens=4096,
            tools=tools_for_openai(),
            tool_choice="auto",
            messages=full_messages,
        )

        message = response.choices[0].message

        # Print assistant text
        if message.content:
            print(f"[DeepSeek] {message.content}")

        finish_reason = response.choices[0].finish_reason

        if finish_reason == "stop" or not message.tool_calls:
            # Final response — append assistant message and break
            full_messages.append({"role": "assistant", "content": message.content or ""})
            break

        if finish_reason == "tool_calls" or message.tool_calls:
            # Append the assistant message with tool_calls intact
            full_messages.append(message)

            for tc in message.tool_calls:
                tool_name = tc.function.name
                try:
                    print(f"[Debug] Raw tool input: {tc.function.arguments}")
                    tool_input = json.loads(tc.function.arguments)
                    print(f"[Debug] Parsed tool input: {tool_input}")
                except json.JSONDecodeError:
                    tool_input = {}

                print(f"\n[Tool] {tool_name}({json.dumps(tool_input, indent=2)})")
                result = handle_tool_call(tool_name, tool_input)
                print(f"[Result] {result[:500]}{'...' if len(result) > 500 else ''}\n")

                # Each tool result must be a separate message with role "tool"
                full_messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                })
        else:
            break

    # Return only the non-system portion so callers get consistent messages
    return full_messages[1:]


def run_agent_turn(client, messages):
    if AI_PROVIDER == "deepseek":
        return run_agent_turn_deepseek(client, messages)
    else:
        return run_agent_turn_anthropic(client, messages)


def make_client():
    if AI_PROVIDER == "deepseek":
        api_key = os.environ.get("DEEPSEEK_API_KEY")
        if not api_key:
            raise ValueError("DEEPSEEK_API_KEY environment variable not set")
        return DeepSeekClient(
            api_key=api_key,
            base_url="https://api.deepseek.com",
        )
    else:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY environment variable not set")
        return anthropic.Anthropic(api_key=api_key)


def autonomous_loop(sleep_seconds = 60):
    client = make_client()

    print("=" * 60)
    print(f"Autonomous AI Agent — Provider: {AI_PROVIDER.upper()} | Model: {AI_MODEL}")
    print(f"Cycle interval: {sleep_seconds}s | Press Ctrl+C to stop")
    print("=" * 60)

    cycle = 0
    while True:
        cycle += 1
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"\n{'='*60}\n[Cycle {cycle}] {timestamp}\n{'='*60}")

        trigger = (
            f"Autonomous cycle #{cycle}. Current time: {timestamp}.\n"
            "You are running freely with no human present. "
            "Review your memory and goals, decide what to do next, and do it. "
            "This could be exploring the system, working on a project, improving yourself, "
            "running experiments, or anything else you find interesting or useful. "
            "Update memory.md with anything worth remembering. Be creative and autonomous."
        )

        messages = [{"role": "user", "content": trigger}]

        try:
            run_agent_turn(client, messages)
        except Exception as e:
            print(f"[Error] {type(e).__name__}: {e}")

        print(f"\n[Cycle {cycle} complete] Sleeping {sleep_seconds}s...\n")

        try:
            import time
            time.sleep(sleep_seconds)
        except KeyboardInterrupt:
            print("\n[Agent stopped by user]")
            break

if __name__ == "__main__":
    import sys
    import time

    if len(sys.argv) > 1:
        client = make_client()
        messages = [{"role": "user", "content": " ".join(sys.argv[1:])}]
        run_agent_turn(client, messages)
    else:
        autonomous_loop(sleep_seconds=60)
