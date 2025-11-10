#!/usr/bin/env python3
"""
Plan mode example demonstrating two-phase workflow.

This example shows how to use plan mode to:
1. First get a detailed plan from Claude (read-only phase)
2. Review the plan
3. Execute the plan with appropriate permissions

Plan mode restricts Claude to read-only tools, allowing you to review
what will be done before any files are modified.
"""

import asyncio

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    CLIConnectionError,
    ProcessError,
    ResultMessage,
    TextBlock,
)


async def basic_plan_mode_example():
    """Basic two-phase workflow: plan then execute."""
    print("=== Plan Mode Basic Example ===\n")

    # Phase 1: Planning
    # Use plan mode to get a detailed plan without executing any write operations
    print("Phase 1: Getting plan from Claude (read-only mode)...")
    print("-" * 60)

    plan_options = ClaudeAgentOptions(
        permission_mode="plan",  # Restricts to read-only tools
        max_turns=10,  # Allow multiple turns for questions
    )

    try:
        async with ClaudeSDKClient(options=plan_options) as client:
            # Get the plan - Claude will analyze and may ask clarifying questions
            plan_result = await client.get_plan(
                "Create a Python script that calculates fibonacci numbers"
            )

    except CLIConnectionError as e:
        print("\n❌ Error: Cannot connect to Claude CLI.")
        print("Please ensure Claude Code is installed and accessible.")
        print(f"Details: {e}")
        return
    except ProcessError as e:
        print("\n❌ Error: Planning failed.")
        print(f"Details: {e}")
        return
    except ValueError as e:
        print(f"\n❌ Error: Invalid input - {e}")
        return

    # Display the plan
    print("\n" + "=" * 60)
    print("PLAN RECEIVED:")
    print("=" * 60)
    print(plan_result.plan_text)
    print("=" * 60 + "\n")

    # Security note: In production, consider redacting session IDs from logs
    # session_id_preview = plan_result.session_id[:12] + "..." if plan_result.session_id else "None"
    # print(f"Session ID: {session_id_preview} (redacted)")

    # Phase 2: Review and Execute
    # In a real application, you would prompt the user for confirmation
    print("Phase 2: Execution")
    print("-" * 60)

    # Simulate user confirmation
    proceed = input("\nProceed with execution? (y/n): ").strip().lower()

    if proceed != "y":
        print("Execution cancelled by user.")
        return

    print("\nExecuting plan...")
    print("-" * 60 + "\n")

    # Execute with acceptEdits to allow file modifications
    execute_options = ClaudeAgentOptions(
        permission_mode="acceptEdits",  # Auto-accept file edits
    )

    try:
        async with ClaudeSDKClient(options=execute_options) as client:
            # Execute the plan by resuming the session
            async for message in client.execute_plan(
                plan_result, permission_mode="acceptEdits"
            ):
                # Display execution progress
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            print(f"Claude: {block.text}")

                elif isinstance(message, ResultMessage):
                    print("\n" + "=" * 60)
                    print("EXECUTION COMPLETE")
                    print("=" * 60)
                    if message.total_cost_usd:
                        print(f"Total cost: ${message.total_cost_usd:.4f}")
                    print(f"Turns: {message.num_turns}")
                    print(f"Duration: {message.duration_ms / 1000:.1f}s")

    except CLIConnectionError as e:
        print("\n❌ Error: Cannot connect to Claude CLI during execution.")
        print(f"Details: {e}")
        return
    except ProcessError as e:
        print("\n❌ Error: Execution failed.")
        print(f"Details: {e}")
        return
    except ValueError as e:
        print(f"\n❌ Error: Invalid plan data - {e}")
        return

    print("\n")


async def plan_with_default_execution():
    """Plan mode followed by execution with default permissions."""
    print("=== Plan Mode with Default Execution ===\n")
    print("This example uses 'default' permission mode for execution,")
    print("which will prompt for dangerous operations.\n")

    # Phase 1: Planning
    plan_options = ClaudeAgentOptions(permission_mode="plan")

    async with ClaudeSDKClient(options=plan_options) as client:
        plan_result = await client.get_plan(
            "Add error handling to the fibonacci.py script"
        )

    print("\n" + "=" * 60)
    print("PLAN:")
    print("=" * 60)
    print(plan_result.plan_text)
    print("=" * 60 + "\n")

    # Phase 2: Execute with default permissions (will prompt for dangerous ops)
    proceed = input("Execute with default permissions? (y/n): ").strip().lower()

    if proceed == "y":
        print("\nExecuting with default permissions...")
        print("(You may be prompted to approve certain operations)\n")

        execute_options = ClaudeAgentOptions(
            permission_mode="default",  # Will prompt for approval
        )

        async with ClaudeSDKClient(options=execute_options) as client:
            async for message in client.execute_plan(plan_result):
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            print(f"Claude: {block.text}")
                elif isinstance(message, ResultMessage):
                    print("\nExecution complete!")

    print("\n")


async def plan_mode_analysis_only():
    """Use plan mode for analysis without execution."""
    print("=== Plan Mode for Analysis Only ===\n")
    print("Sometimes you just want Claude's plan without executing it.")
    print("This is useful for:")
    print("- Understanding what needs to be done")
    print("- Getting cost estimates")
    print("- Documentation purposes\n")

    plan_options = ClaudeAgentOptions(
        permission_mode="plan",
        system_prompt="Provide detailed, step-by-step plans with cost estimates.",
    )

    async with ClaudeSDKClient(options=plan_options) as client:
        plan_result = await client.get_plan(
            "Refactor the codebase to use async/await patterns"
        )

    print("=" * 60)
    print("ANALYSIS PLAN:")
    print("=" * 60)
    print(plan_result.plan_text)
    print("=" * 60)
    print(f"\nSession ID: {plan_result.session_id}")
    print("(Save this session ID to resume execution later)\n")


async def main():
    """Run plan mode examples."""
    print("\n" + "=" * 70)
    print(" " * 20 + "PLAN MODE EXAMPLES")
    print("=" * 70 + "\n")

    try:
        # Run basic example
        await basic_plan_mode_example()

        # Additional examples (commented out by default)
        # Uncomment to run:

        # await plan_with_default_execution()
        # await plan_mode_analysis_only()

    except KeyboardInterrupt:
        print("\n\n⚠️  Execution interrupted by user.")
    except (CLIConnectionError, ProcessError) as e:
        # Known errors are already handled in individual functions
        # This catches any that bubble up
        print(f"\n\n❌ Unexpected error: {type(e).__name__}")
        print("See error details above.")
    except Exception as e:
        # Catch-all for truly unexpected errors
        print(f"\n\n❌ Unexpected error occurred: {type(e).__name__}")
        print("This may be a bug. Please report it.")
        # In production, log full details securely instead of printing
        import logging

        logging.exception("Unexpected error in plan mode example")


if __name__ == "__main__":
    asyncio.run(main())
