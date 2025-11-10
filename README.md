# Claude Agent SDK for Python

Python SDK for Claude Agent. See the [Claude Agent SDK documentation](https://docs.anthropic.com/en/docs/claude-code/sdk/sdk-python) for more information.

## Installation

```bash
pip install claude-agent-sdk
```

**Prerequisites:**
- Python 3.10+
- Node.js
- Claude Code 2.0.0+: `npm install -g @anthropic-ai/claude-code`

## Quick Start

```python
import anyio
from claude_agent_sdk import query

async def main():
    async for message in query(prompt="What is 2 + 2?"):
        print(message)

anyio.run(main)
```

## Basic Usage: query()

`query()` is an async function for querying Claude Code. It returns an `AsyncIterator` of response messages. See [src/claude_agent_sdk/query.py](src/claude_agent_sdk/query.py).

```python
from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, TextBlock

# Simple query
async for message in query(prompt="Hello Claude"):
    if isinstance(message, AssistantMessage):
        for block in message.content:
            if isinstance(block, TextBlock):
                print(block.text)

# With options
options = ClaudeAgentOptions(
    system_prompt="You are a helpful assistant",
    max_turns=1
)

async for message in query(prompt="Tell me a joke", options=options):
    print(message)
```

### Using Tools

```python
options = ClaudeAgentOptions(
    allowed_tools=["Read", "Write", "Bash"],
    permission_mode='acceptEdits'  # auto-accept file edits
)

async for message in query(
    prompt="Create a hello.py file",
    options=options
):
    # Process tool use and results
    pass
```

### Working Directory

```python
from pathlib import Path

options = ClaudeAgentOptions(
    cwd="/path/to/project"  # or Path("/path/to/project")
)
```

## ClaudeSDKClient

`ClaudeSDKClient` supports bidirectional, interactive conversations with Claude
Code. See [src/claude_agent_sdk/client.py](src/claude_agent_sdk/client.py).

Unlike `query()`, `ClaudeSDKClient` additionally enables **custom tools** and **hooks**, both of which can be defined as Python functions.

### Custom Tools (as In-Process SDK MCP Servers)

A **custom tool** is a Python function that you can offer to Claude, for Claude to invoke as needed.

Custom tools are implemented in-process MCP servers that run directly within your Python application, eliminating the need for separate processes that regular MCP servers require.

For an end-to-end example, see [MCP Calculator](examples/mcp_calculator.py).

#### Creating a Simple Tool

```python
from claude_agent_sdk import tool, create_sdk_mcp_server, ClaudeAgentOptions, ClaudeSDKClient

# Define a tool using the @tool decorator
@tool("greet", "Greet a user", {"name": str})
async def greet_user(args):
    return {
        "content": [
            {"type": "text", "text": f"Hello, {args['name']}!"}
        ]
    }

# Create an SDK MCP server
server = create_sdk_mcp_server(
    name="my-tools",
    version="1.0.0",
    tools=[greet_user]
)

# Use it with Claude
options = ClaudeAgentOptions(
    mcp_servers={"tools": server},
    allowed_tools=["mcp__tools__greet"]
)

async with ClaudeSDKClient(options=options) as client:
    await client.query("Greet Alice")

    # Extract and print response
    async for msg in client.receive_response():
        print(msg)
```

#### Benefits Over External MCP Servers

- **No subprocess management** - Runs in the same process as your application
- **Better performance** - No IPC overhead for tool calls
- **Simpler deployment** - Single Python process instead of multiple
- **Easier debugging** - All code runs in the same process
- **Type safety** - Direct Python function calls with type hints

#### Migration from External Servers

```python
# BEFORE: External MCP server (separate process)
options = ClaudeAgentOptions(
    mcp_servers={
        "calculator": {
            "type": "stdio",
            "command": "python",
            "args": ["-m", "calculator_server"]
        }
    }
)

# AFTER: SDK MCP server (in-process)
from my_tools import add, subtract  # Your tool functions

calculator = create_sdk_mcp_server(
    name="calculator",
    tools=[add, subtract]
)

options = ClaudeAgentOptions(
    mcp_servers={"calculator": calculator}
)
```

#### Mixed Server Support

You can use both SDK and external MCP servers together:

```python
options = ClaudeAgentOptions(
    mcp_servers={
        "internal": sdk_server,      # In-process SDK server
        "external": {                # External subprocess server
            "type": "stdio",
            "command": "external-server"
        }
    }
)
```

### Hooks

A **hook** is a Python function that the Claude Code *application* (*not* Claude) invokes at specific points of the Claude agent loop. Hooks can provide deterministic processing and automated feedback for Claude. Read more in [Claude Code Hooks Reference](https://docs.anthropic.com/en/docs/claude-code/hooks).

For more examples, see examples/hooks.py.

#### Example

```python
from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient, HookMatcher

async def check_bash_command(input_data, tool_use_id, context):
    tool_name = input_data["tool_name"]
    tool_input = input_data["tool_input"]
    if tool_name != "Bash":
        return {}
    command = tool_input.get("command", "")
    block_patterns = ["foo.sh"]
    for pattern in block_patterns:
        if pattern in command:
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"Command contains invalid pattern: {pattern}",
                }
            }
    return {}

options = ClaudeAgentOptions(
    allowed_tools=["Bash"],
    hooks={
        "PreToolUse": [
            HookMatcher(matcher="Bash", hooks=[check_bash_command]),
        ],
    }
)

async with ClaudeSDKClient(options=options) as client:
    # Test 1: Command with forbidden pattern (will be blocked)
    await client.query("Run the bash command: ./foo.sh --help")
    async for msg in client.receive_response():
        print(msg)

    print("\n" + "=" * 50 + "\n")

    # Test 2: Safe command that should work
    await client.query("Run the bash command: echo 'Hello from hooks example!'")
    async for msg in client.receive_response():
        print(msg)
```

### Plan Mode

**Plan mode** is a special permission mode that restricts Claude to read-only operations, allowing you to review what Claude plans to do before any files are modified. This enables a two-phase workflow:

1. **Planning Phase** - Claude analyzes your request and generates a detailed plan (read-only)
2. **Execution Phase** - After review, Claude executes the approved plan

During planning, Claude may use the **MultipleChoiceQuestion** tool to ask clarifying questions about ambiguous requirements. When running interactively, these appear as Quick Replies in the CLI. The SDK handles question/answer flow automatically through normal message streams.

#### Basic Usage

```python
from claude_agent_sdk import ClaudeAgentOptions, ClaudeSDKClient

async with ClaudeSDKClient() as client:
    # Phase 1: Get plan (read-only mode)
    plan_options = ClaudeAgentOptions(permission_mode="plan")
    client.options = plan_options

    plan_result = await client.get_plan(
        "Create a Python script that calculates fibonacci numbers"
    )

    # Review the plan
    print("Plan:")
    print(plan_result.plan_text)

    # Phase 2: Execute plan (if approved)
    if input("Execute? (y/n): ") == "y":
        async for msg in client.execute_plan(plan_result, permission_mode="acceptEdits"):
            # Process execution messages
            pass
```

#### Permission Modes

- `"plan"` - Read-only mode for planning (restricts to safe tools)
- `"default"` - Prompts for approval on dangerous operations
- `"acceptEdits"` - Auto-accepts file edits (recommended for execution)
- `"bypassPermissions"` - Allows all tools without prompts (use with caution)

#### Questions During Planning

Claude may ask clarifying questions using the MultipleChoiceQuestion tool:

```python
async with ClaudeSDKClient(options=plan_options) as client:
    await client.query("Build a user authentication system with social login")

    async for message in client.receive_response():
        if isinstance(message, AssistantMessage):
            for block in message.content:
                # Claude asking questions appears as ToolUseBlock
                if isinstance(block, ToolUseBlock) and block.name == "MultipleChoiceQuestion":
                    print(f"Question: {block.input}")

        elif isinstance(message, UserMessage):
            for block in message.content:
                # Answers appear as ToolResultBlock
                if isinstance(block, ToolResultBlock):
                    print(f"Answer: {block.content}")
```

The CLI handles the interactive question UI automatically. The SDK receives questions and answers as normal tool messages - no special handling needed.

#### Examples

See [examples/plan_mode_basic.py](examples/plan_mode_basic.py) for a complete two-phase workflow example.

See [examples/plan_mode_with_questions.py](examples/plan_mode_with_questions.py) for examples showing how MultipleChoiceQuestion works during planning.

#### Benefits

- **Review before execution** - See what Claude will do before files are modified
- **Cost estimation** - Understand the scope before committing resources
- **Clarifying questions** - Claude asks questions to resolve ambiguities
- **Safe exploration** - Analyze codebases without making changes
- **Approval workflows** - Integrate human approval into automated processes


## Types

See [src/claude_agent_sdk/types.py](src/claude_agent_sdk/types.py) for complete type definitions:
- `ClaudeAgentOptions` - Configuration options
- `AssistantMessage`, `UserMessage`, `SystemMessage`, `ResultMessage` - Message types
- `TextBlock`, `ToolUseBlock`, `ToolResultBlock` - Content blocks

## Error Handling

```python
from claude_agent_sdk import (
    ClaudeSDKError,      # Base error
    CLINotFoundError,    # Claude Code not installed
    CLIConnectionError,  # Connection issues
    ProcessError,        # Process failed
    CLIJSONDecodeError,  # JSON parsing issues
)

try:
    async for message in query(prompt="Hello"):
        pass
except CLINotFoundError:
    print("Please install Claude Code")
except ProcessError as e:
    print(f"Process failed with exit code: {e.exit_code}")
except CLIJSONDecodeError as e:
    print(f"Failed to parse response: {e}")
```

See [src/claude_agent_sdk/_errors.py](src/claude_agent_sdk/_errors.py) for all error types.

## Security Best Practices

When using the SDK, especially in production environments, follow these security guidelines:

### Session ID Handling

Session IDs from `PlanResult` and `ResultMessage` should be treated as sensitive identifiers:

```python
# ✅ Good: Redact session IDs in logs
session_id_preview = plan_result.session_id[:12] + "..." if plan_result.session_id else "None"
logger.info(f"Plan generated - Session: {session_id_preview}")

# ❌ Bad: Exposing full session IDs
print(f"Session ID: {plan_result.session_id}")  # Don't log full IDs
```

### Error Messages

Avoid exposing internal details in user-facing error messages:

```python
try:
    plan = await client.get_plan(user_input)
except CLIConnectionError:
    # ✅ Good: User-friendly message
    print("Unable to connect. Please check your setup.")
except ProcessError as e:
    # ✅ Good: Log details securely, show generic message to user
    logger.error(f"Planning failed: {e}", exc_info=True)
    print("An error occurred during planning. Please try again.")
except Exception as e:
    # ✅ Good: Don't expose raw exceptions to users
    logger.exception("Unexpected error")
    print("An unexpected error occurred. Support has been notified.")
```

### Input Validation

Always validate and sanitize user inputs before passing to Claude:

```python
# ✅ Good: Validate input
if not prompt or len(prompt) > 10000:
    raise ValueError("Invalid prompt length")

# ✅ Good: Sanitize if needed
prompt = prompt.strip()

# Use the SDK's built-in validation
try:
    plan = await client.get_plan(prompt)  # Raises ValueError if empty
except ValueError as e:
    print(f"Invalid input: {e}")
```

### Permission Modes

Choose appropriate permission modes based on trust level:

```python
# For untrusted/user-generated content
options = ClaudeAgentOptions(permission_mode="plan")  # Read-only

# For reviewed plans
options = ClaudeAgentOptions(permission_mode="default")  # Prompts for dangerous ops

# For trusted automation
options = ClaudeAgentOptions(permission_mode="acceptEdits")  # Auto-accept edits

# Only for fully trusted scenarios
options = ClaudeAgentOptions(permission_mode="bypassPermissions")  # All tools
```

### Logging Best Practices

When logging SDK operations, redact sensitive information:

```python
import logging

# ✅ Good: Structured logging with redaction
logger.info("Plan generated", extra={
    "session_id": plan_result.session_id[:12] + "...",
    "plan_length": len(plan_result.plan_text),
    "message_count": len(plan_result.messages)
})

# ❌ Bad: Logging full plan text (may contain sensitive info)
logger.info(f"Plan: {plan_result.plan_text}")
```

### Audit Trail

For production systems, maintain an audit trail:

```python
async def audited_plan_execution(user_id: str, prompt: str):
    """Execute plan with full audit logging."""
    audit_log = {
        "user_id": user_id,
        "timestamp": datetime.utcnow().isoformat(),
        "action": "plan_generation",
        "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest()
    }

    try:
        plan = await client.get_plan(prompt)
        audit_log["status"] = "success"
        audit_log["session_id"] = plan.session_id
    except Exception as e:
        audit_log["status"] = "failed"
        audit_log["error_type"] = type(e).__name__
        raise
    finally:
        secure_audit_logger.info(json.dumps(audit_log))
```

## Available Tools

See the [Claude Code documentation](https://docs.anthropic.com/en/docs/claude-code/settings#tools-available-to-claude) for a complete list of available tools.

## Examples

See [examples/quick_start.py](examples/quick_start.py) for a complete working example.

See [examples/streaming_mode.py](examples/streaming_mode.py) for comprehensive examples involving `ClaudeSDKClient`. You can even run interactive examples in IPython from [examples/streaming_mode_ipython.py](examples/streaming_mode_ipython.py).

## Migrating from Claude Code SDK

If you're upgrading from the Claude Code SDK (versions < 0.1.0), please see the [CHANGELOG.md](CHANGELOG.md#010) for details on breaking changes and new features, including:

- `ClaudeCodeOptions` → `ClaudeAgentOptions` rename
- Merged system prompt configuration
- Settings isolation and explicit control
- New programmatic subagents and session forking features

## Development

If you're contributing to this project, run the initial setup script to install git hooks:

```bash
./scripts/initial-setup.sh
```

This installs a pre-push hook that runs lint checks before pushing, matching the CI workflow. To skip the hook temporarily, use `git push --no-verify`.

## License

MIT
