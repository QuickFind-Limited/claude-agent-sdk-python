#!/usr/bin/env python3
"""
Plan mode with MultipleChoiceQuestion handling.

This example demonstrates how Claude uses the MultipleChoiceQuestion tool
during plan mode to ask clarifying questions before generating a plan.

Key points:
- MultipleChoiceQuestion is an internal tool Claude uses in plan mode
- Questions flow through the normal message stream (no special handling needed)
- The CLI automatically presents questions with a Quick Replies UI
- Answers come back as ToolResultBlocks in UserMessages
- The SDK automatically handles the question/answer flow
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
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)


async def plan_with_automatic_questions():
    """
    Example showing how questions work during plan mode.

    When you provide an ambiguous prompt, Claude will use the
    MultipleChoiceQuestion tool to ask for clarification. The CLI
    will present these as interactive Quick Replies, and the SDK
    will receive the questions and answers in the message stream.
    """
    print("=== Plan Mode with Automatic Questions ===\n")
    print("This example uses an ambiguous prompt to trigger Claude's")
    print("MultipleChoiceQuestion tool during planning.\n")
    print("When running interactively, you'll see Quick Replies UI in the CLI.")
    print("The SDK receives questions and answers as normal tool messages.\n")

    plan_options = ClaudeAgentOptions(
        permission_mode="plan",
        max_turns=15,  # Allow enough turns for multiple questions
    )

    try:
        async with ClaudeSDKClient(options=plan_options) as client:
            # Use an ambiguous prompt that will likely trigger questions
            prompt = (
                "Build a user authentication system with social login support. "
                "It should be secure and scalable."
            )

            print(f"Prompt: {prompt}\n")
            print("-" * 70 + "\n")

            # Send the prompt
            await client.query(prompt)

            # Collect messages and track questions
            questions_asked = []
            answers_received = []
            plan_text = ""

            # Receive all messages until plan is complete
            async for message in client.receive_response():
                # Track MultipleChoiceQuestion tool uses
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            # Accumulate plan text
                            plan_text += block.text + "\n"
                            print(f"Claude: {block.text}")

                        elif isinstance(block, ToolUseBlock):
                            if block.name == "MultipleChoiceQuestion":
                                # Claude is asking a question
                                questions_asked.append(block)
                                print("\n[Question Tool Used]")
                                print(f"  Tool ID: {block.id}")

                                # Extract and display question details
                                questions = block.input.get("questions", [])
                                for i, q in enumerate(questions, 1):
                                    print(f"\n  Question {i}:")
                                    print(f"    {q.get('question', 'N/A')}")
                                    print("    Options:")
                                    for opt in q.get("options", []):
                                        print(f"      - {opt.get('label', 'N/A')}")
                            else:
                                # Other tools during planning (rare)
                                print(f"\n[Tool Used: {block.name}]")

                # Track answers to questions
                elif isinstance(message, UserMessage):
                    # UserMessage during planning typically contains tool results
                    for block in message.content:
                        if isinstance(block, ToolResultBlock):
                            # This is an answer to a MultipleChoiceQuestion
                            answers_received.append(block)
                            print("\n[Answer Received]")
                            print(f"  For Tool ID: {block.tool_use_id}")
                            if block.content:
                                print(f"  Response: {block.content}")

                # Final result
                elif isinstance(message, ResultMessage):
                    print("\n" + "=" * 70)
                    print("PLANNING COMPLETE")
                    print("=" * 70)
                    print(f"\nQuestions asked: {len(questions_asked)}")
                    print(f"Answers received: {len(answers_received)}")

                    if message.total_cost_usd:
                        print(f"Cost: ${message.total_cost_usd:.4f}")
                    print(f"Turns: {message.num_turns}")

            # Display the final plan
            if plan_text:
                print("\n" + "=" * 70)
                print("FINAL PLAN:")
                print("=" * 70)
                print(plan_text.strip())
                print("=" * 70)

    except CLIConnectionError as e:
        print("\n❌ Error: Cannot connect to Claude CLI.")
        print(f"Details: {e}")
        return
    except ProcessError as e:
        print("\n❌ Error: Planning failed.")
        print(f"Details: {e}")
        return

    print("\n")


async def observe_question_flow():
    """
    Detailed example showing the exact message flow with questions.

    This example logs every message to show how MultipleChoiceQuestion
    flows through the system.
    """
    print("=== Observing Question Message Flow ===\n")
    print("This example shows the detailed message flow when Claude")
    print("asks questions during plan mode.\n")

    plan_options = ClaudeAgentOptions(
        permission_mode="plan",
        max_turns=10,
    )

    async with ClaudeSDKClient(options=plan_options) as client:
        # Prompt that should trigger questions
        await client.query(
            "Create a REST API for managing user profiles with various authentication methods"
        )

        message_count = 0

        async for message in client.receive_response():
            message_count += 1
            msg_type = type(message).__name__

            print(f"\n{'=' * 70}")
            print(f"MESSAGE #{message_count} - {msg_type}")
            print("=" * 70)

            if isinstance(message, AssistantMessage):
                print(f"Model: {message.model}")
                print(f"Content blocks: {len(message.content)}")

                for i, block in enumerate(message.content, 1):
                    block_type = type(block).__name__
                    print(f"\n  Block {i}: {block_type}")

                    if isinstance(block, TextBlock):
                        preview = (
                            block.text[:100] + "..."
                            if len(block.text) > 100
                            else block.text
                        )
                        print(f"    Text: {preview}")

                    elif isinstance(block, ToolUseBlock):
                        print(f"    Tool: {block.name}")
                        print(f"    ID: {block.id}")

                        if block.name == "MultipleChoiceQuestion":
                            print("    [This is Claude asking a clarifying question]")

                            # Show question structure
                            questions = block.input.get("questions", [])
                            print(f"    Number of questions: {len(questions)}")

                            for q in questions:
                                print(f"      Q: {q.get('question', 'N/A')[:80]}...")
                                print(f"         Options: {len(q.get('options', []))}")

            elif isinstance(message, UserMessage):
                print(f"Content blocks: {len(message.content)}")

                for i, block in enumerate(message.content, 1):
                    if isinstance(block, ToolResultBlock):
                        print(f"\n  Block {i}: ToolResultBlock")
                        print(f"    Tool Use ID: {block.tool_use_id}")
                        print("    [This is the answer to a MultipleChoiceQuestion]")

                        if block.content:
                            # The answer is typically a JSON string with the selected options
                            preview = str(block.content)[:100]
                            print(f"    Answer: {preview}...")

            elif isinstance(message, ResultMessage):
                print(f"Session ID: {message.session_id}")
                print(f"Turns: {message.num_turns}")
                print(f"Duration: {message.duration_ms}ms")

    print("\n")


async def plan_with_custom_handling():
    """
    Example showing how you could add custom handling around questions.

    While the CLI handles questions automatically, you might want to:
    - Log questions for analytics
    - Track which questions Claude asks
    - Measure decision-making patterns
    """
    print("=== Plan Mode with Custom Question Tracking ===\n")

    plan_options = ClaudeAgentOptions(permission_mode="plan")

    # Track question analytics
    question_analytics = {
        "total_questions": 0,
        "questions_by_topic": [],
        "avg_options_per_question": 0,
    }

    async with ClaudeSDKClient(options=plan_options) as client:
        await client.query(
            "Implement a caching layer for a web application with different strategies"
        )

        async for message in client.receive_response():
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        print(f"Claude: {block.text}")

                    elif (
                        isinstance(block, ToolUseBlock)
                        and block.name == "MultipleChoiceQuestion"
                    ):
                        # Custom analytics on questions
                        questions = block.input.get("questions", [])
                        question_analytics["total_questions"] += len(questions)

                        for q in questions:
                            question_analytics["questions_by_topic"].append(
                                {
                                    "question": q.get("question", ""),
                                    "num_options": len(q.get("options", [])),
                                    "header": q.get("header", ""),
                                }
                            )

                        print("\n[Question detected - logged to analytics]")

            elif isinstance(message, ResultMessage):
                # Calculate analytics
                if question_analytics["total_questions"] > 0:
                    total_options = sum(
                        q["num_options"]
                        for q in question_analytics["questions_by_topic"]
                    )
                    question_analytics["avg_options_per_question"] = (
                        total_options / question_analytics["total_questions"]
                    )

                print("\n" + "=" * 70)
                print("QUESTION ANALYTICS:")
                print("=" * 70)
                print(f"Total questions asked: {question_analytics['total_questions']}")
                print(
                    f"Avg options per question: {question_analytics['avg_options_per_question']:.1f}"
                )

                if question_analytics["questions_by_topic"]:
                    print("\nQuestions asked:")
                    for i, q in enumerate(question_analytics["questions_by_topic"], 1):
                        print(f"\n  {i}. {q['header']}")
                        print(f"     {q['question'][:80]}...")
                        print(f"     Options: {q['num_options']}")

    print("\n")


async def main():
    """Run examples demonstrating MultipleChoiceQuestion handling."""
    print("\n" + "=" * 70)
    print(" " * 15 + "PLAN MODE WITH QUESTIONS EXAMPLES")
    print("=" * 70 + "\n")

    print("NOTE: When running in an interactive terminal, you'll see")
    print("      Claude's questions presented as Quick Replies UI.")
    print("      The SDK receives these as normal tool messages.\n")

    try:
        # Run the automatic questions example
        await plan_with_automatic_questions()

        # Additional examples (commented out by default)
        # Uncomment to run:

        # await observe_question_flow()
        # await plan_with_custom_handling()

    except KeyboardInterrupt:
        print("\n\nExecution interrupted by user.")
    except Exception as e:
        print(f"\n\nError: {e}")
        raise


if __name__ == "__main__":
    asyncio.run(main())
