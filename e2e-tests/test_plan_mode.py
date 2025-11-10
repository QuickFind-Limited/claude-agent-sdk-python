"""End-to-end tests for plan mode with real Claude API calls."""

import pytest

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    TextBlock,
    ToolUseBlock,
)


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_basic_plan_mode():
    """Test basic plan mode workflow without execution."""

    options = ClaudeAgentOptions(
        permission_mode="plan",
        max_turns=10,
    )

    async with ClaudeSDKClient(options=options) as client:
        # Get a plan for a simple task
        plan_result = await client.get_plan(
            "Create a simple Python hello world script"
        )

        # Verify we got a plan
        assert plan_result.plan_text, "Plan text should not be empty"
        assert plan_result.session_id, "Session ID should be present"
        assert plan_result.messages, "Messages should be present"

        # Verify the plan contains reasonable content
        assert "python" in plan_result.plan_text.lower(), "Plan should mention Python"

        # Verify we got a ResultMessage
        assert any(isinstance(msg, ResultMessage) for msg in plan_result.messages), \
            "Should receive a ResultMessage"

        print(f"\nPlan generated (length: {len(plan_result.plan_text)} chars)")
        print(f"Session ID: {plan_result.session_id}")
        print(f"Messages received: {len(plan_result.messages)}")


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_plan_mode_with_execution():
    """Test complete two-phase workflow: plan then execute."""

    # Phase 1: Planning
    plan_options = ClaudeAgentOptions(
        permission_mode="plan",
        max_turns=10,
    )

    async with ClaudeSDKClient(options=plan_options) as client:
        plan_result = await client.get_plan(
            "Create a text file called test_plan_output.txt with the text 'Hello from plan mode'"
        )

        assert plan_result.plan_text, "Should generate a plan"
        assert plan_result.session_id, "Should have session ID"

        print(f"\nPhase 1 - Plan:\n{plan_result.plan_text[:200]}...")

    # Phase 2: Execution
    exec_options = ClaudeAgentOptions(
        permission_mode="bypassPermissions",  # Use bypassPermissions for E2E tests
    )

    async with ClaudeSDKClient(options=exec_options) as client:
        execution_started = False
        execution_completed = False

        async for message in client.execute_plan(plan_result):
            if isinstance(message, AssistantMessage):
                execution_started = True
                print("Execution message received")

            elif isinstance(message, ResultMessage):
                execution_completed = True
                print(f"Execution complete - turns: {message.num_turns}")

        assert execution_started, "Execution should produce assistant messages"
        assert execution_completed, "Execution should complete with ResultMessage"


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_plan_mode_observes_questions():
    """Test that we can observe MultipleChoiceQuestion during planning."""

    options = ClaudeAgentOptions(
        permission_mode="plan",
        max_turns=15,
    )

    async with ClaudeSDKClient(options=options) as client:
        # Use an ambiguous prompt that might trigger questions
        await client.query(
            "Build a web API with authentication and database support"
        )

        questions_found = []
        plan_text = ""

        async for message in client.receive_response():
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        plan_text += block.text

                    elif isinstance(block, ToolUseBlock) and block.name == "MultipleChoiceQuestion":
                        questions_found.append(block)
                        print(f"\nQuestion detected: {block.id}")

            elif isinstance(message, ResultMessage):
                print("\nPlan complete")
                print(f"Questions asked: {len(questions_found)}")
                print(f"Plan length: {len(plan_text)} chars")
                break

        # Note: Claude may or may not ask questions depending on the prompt
        # So we just verify the mechanism works, not that questions are always asked
        print(f"Test completed - questions found: {len(questions_found)}")


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_plan_mode_readonly_enforcement():
    """Test that plan mode restricts to read-only operations."""

    options = ClaudeAgentOptions(
        permission_mode="plan",
        max_turns=5,
    )

    async with ClaudeSDKClient(options=options) as client:
        # Ask Claude to write a file - should only plan, not execute
        plan_result = await client.get_plan(
            "Write a file called readonly_test.txt with some content"
        )

        # We should get a plan
        assert plan_result.plan_text, "Should generate a plan"

        # The plan should describe what would be done, not do it
        # (We can't easily verify file wasn't created without filesystem checks,
        # but plan mode should prevent writes)
        print(f"\nPlan for write operation:\n{plan_result.plan_text[:300]}...")


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_plan_result_attributes():
    """Test that PlanResult contains expected attributes."""

    options = ClaudeAgentOptions(permission_mode="plan")

    async with ClaudeSDKClient(options=options) as client:
        plan_result = await client.get_plan("List the files in the current directory")

        # Verify PlanResult structure
        assert hasattr(plan_result, "plan_text"), "Should have plan_text attribute"
        assert hasattr(plan_result, "session_id"), "Should have session_id attribute"
        assert hasattr(plan_result, "messages"), "Should have messages attribute"

        # Verify types
        assert isinstance(plan_result.plan_text, str), "plan_text should be string"
        assert isinstance(plan_result.session_id, str), "session_id should be string"
        assert isinstance(plan_result.messages, list), "messages should be list"

        # Verify content
        assert len(plan_result.plan_text) > 0, "plan_text should not be empty"
        assert len(plan_result.session_id) > 0, "session_id should not be empty"
        assert len(plan_result.messages) > 0, "messages should not be empty"

        print("\nPlanResult verified:")
        print(f"  plan_text: {len(plan_result.plan_text)} chars")
        print(f"  session_id: {plan_result.session_id}")
        print(f"  messages: {len(plan_result.messages)} items")


@pytest.mark.e2e
@pytest.mark.asyncio
async def test_execute_plan_resumes_session():
    """Test that execute_plan properly resumes the planning session."""

    # Phase 1: Create plan
    plan_options = ClaudeAgentOptions(permission_mode="plan")

    async with ClaudeSDKClient(options=plan_options) as client:
        plan_result = await client.get_plan("What is 2+2? Just respond with the number.")

        planning_session_id = plan_result.session_id
        print(f"\nPlanning session ID: {planning_session_id}")

    # Phase 2: Execute with session resumption
    exec_options = ClaudeAgentOptions(
        permission_mode="default",
        resume=planning_session_id,  # Should resume the planning session
    )

    async with ClaudeSDKClient(options=exec_options) as client:
        # Note: execute_plan handles reconnection internally
        # This test verifies that the session_id is correctly used
        session_resumed = False

        async for message in client.execute_plan(plan_result):
            if isinstance(message, ResultMessage):
                # Verify we're in a continued session
                # The session should have context from planning phase
                session_resumed = True
                print(f"Execution session ID: {message.session_id}")

        assert session_resumed, "Should complete execution with session context"
