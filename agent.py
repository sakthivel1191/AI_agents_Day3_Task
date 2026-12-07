import json
from database import (
    get_connection,
    create_run,
    update_run,
    create_pending_action
)
from guardrails import execute_tool
from audit import log_step
from cost_control import (
    MAX_TOKENS,
    MAX_STEPS,
    check_token_limit,
    check_step_limit,
    update_usage,
    daily_cost_alert
)
from tools_registry import TOOLS
def start_agent(user_id, task):
    state = {
        "task": task,
        "current_step": 0,
        "total_tokens": 0,
        "status": "RUNNING"
    }
    run_id = create_run(user_id, state)
    if task == "runaway":
        run_runaway(run_id, state)
        return {
            "run_id": run_id,
            "status": "budget_exceeded"
        }
    tool_args = {
        "send_email": {
            "to": "manager@x.com"
        },
        "delete_record": {
            "record_id": 101
        },
        "query_sales": {},
        "search_kb": {},
        "fetch_api_data": {},
        "draft_email": {},
        "update_crm": {},
        "generate_report": {}
    }
    tool = task if task in TOOLS else "send_email"
    args = tool_args[tool]
    step = 1
    tokens = 10
    if not check_token_limit(0, tokens):
        update_run(run_id, "budget_exceeded", state)
        return {"run_id": run_id, "status": "budget_exceeded"}
    if not check_step_limit(step):
        update_run(run_id, "budget_exceeded", state)
        return {"run_id": run_id, "status": "budget_exceeded"}
    state["current_step"] = step
    state["total_tokens"] = tokens
    if TOOLS[tool] == "SEND_DELETE":
        action_id = create_pending_action(
            run_id,
            tool,
            args
        )
        state["pending_action_id"] = action_id
        log_step(
            run_id,
            step,
            "Agent selected a high-risk tool",
            tool,
            args,
            "Waiting for human approval",
            tokens,
            "PENDING"
        )
        update_usage(run_id, tokens)
        update_run(run_id, "PAUSED", state)
        return {
            "run_id": run_id,
            "action_id": action_id,
            "status": "PENDING"
        }
    result = execute_tool(tool, args)
    log_step(
        run_id,
        step,
        "Agent selected a tool",
        tool,
        args,
        result,
        tokens,
        "COMPLETED"
    )
    update_usage(run_id, tokens)
    state["status"] = "COMPLETED"
    update_run(run_id, "COMPLETED", state)
    daily_cost_alert()
    return {
        "run_id": run_id,
        "status": "COMPLETED",
        "result": result
    }
def run_runaway(run_id, state):
    total_tokens = 0
    for step in range(1, MAX_STEPS + 1):
        tokens = 10
        if not check_token_limit(total_tokens, tokens):
            log_step(
                run_id,
                step,
                "Token budget reached",
                "repeat_tool",
                {},
                "Token limit exceeded",
                0,
                "budget_exceeded"
            )
            break
        total_tokens += tokens
        if step == MAX_STEPS:
            log_step(
                run_id,
                step,
                "Runaway loop detected",
                "repeat_tool",
                {},
                "Maximum step limit reached",
                tokens,
                "budget_exceeded"
            )
            update_usage(run_id, tokens)
            break
        log_step(
            run_id,
            step,
            "Agent wants another tool call",
            "repeat_tool",
            {},
            "Another call requested",
            tokens,
            "RUNNING"
        )
        update_usage(run_id, tokens)
    state["current_step"] = step
    state["total_tokens"] = total_tokens
    state["status"] = "budget_exceeded"
    update_run(run_id, "budget_exceeded", state)
    daily_cost_alert()
def approve_action(action_id):
    conn = get_connection()
    action = conn.execute("""
        SELECT * FROM pending_actions
        WHERE id = ?
    """, (action_id,)).fetchone()
    if not action:
        conn.close()
        return {"error": "Action not found"}
    if action["status"] != "PENDING":
        conn.close()
        return {"error": "Action is not pending"}
    from datetime import datetime, timezone
    expires_at = datetime.fromisoformat(action["expires_at"])
    if datetime.now(timezone.utc) >= expires_at:
        conn.execute("""
            UPDATE pending_actions
            SET status = 'EXPIRED'
            WHERE id = ?
        """, (action_id,))
        conn.commit()
        conn.close()
        return {"error": "Approval request expired"}
    run = conn.execute("""
        SELECT * FROM runs WHERE id = ?
    """, (action["run_id"],)).fetchone()
    if not run:
        conn.close()
        return {"error": "Run not found"}
    if run["status"] == "CANCELLED":
        conn.close()
        return {"error": "Run was cancelled"}
    conn.execute("""
        UPDATE pending_actions
        SET status = 'APPROVED'
        WHERE id = ?
    """, (action_id,))
    conn.commit()
    conn.close()
    args = json.loads(action["args"])
    result = execute_tool(
        action["tool"],
        args,
        approved=True
    )
    state = json.loads(run["state_json"])
    step = state["current_step"] + 1
    tokens = 10
    log_step(
        action["run_id"],
        step,
        "Human approved the action",
        action["tool"],
        args,
        result,
        tokens,
        "COMPLETED"
    )
    state["current_step"] = step
    state["total_tokens"] += tokens
    state["status"] = "COMPLETED"
    update_usage(action["run_id"], tokens)
    update_run(
        action["run_id"],
        "COMPLETED",
        state
    )
    daily_cost_alert()
    return {
        "message": result["message"],
        "status": "COMPLETED"
    }
def reject_action(action_id):
    conn = get_connection()
    action = conn.execute("""
        SELECT * FROM pending_actions
        WHERE id = ?
    """, (action_id,)).fetchone()
    if not action:
        conn.close()
        return {"error": "Action not found"}
    if action["status"] != "PENDING":
        conn.close()
        return {"error": "Action is not pending"}
    from datetime import datetime, timezone
    expires_at = datetime.fromisoformat(action["expires_at"])
    if datetime.now(timezone.utc) >= expires_at:
        conn.execute("""
            UPDATE pending_actions
            SET status = 'EXPIRED'
            WHERE id = ?
        """, (action_id,))
        conn.commit()
        conn.close()
        return {"error": "Approval request expired"}
    run = conn.execute("""
        SELECT * FROM runs WHERE id = ?
    """, (action["run_id"],)).fetchone()
    if not run:
        conn.close()
        return {"error": "Run not found"}
    if run["status"] == "CANCELLED":
        conn.close()
        return {"error": "Run was cancelled"}
    conn.execute("""
        UPDATE pending_actions
        SET status = 'REJECTED'
        WHERE id = ?
    """, (action_id,))
    conn.commit()
    conn.close()
    state = json.loads(run["state_json"])
    step = state["current_step"] + 1
    log_step(
        action["run_id"],
        step,
        "Human rejected the action",
        action["tool"],
        json.loads(action["args"]),
        "Agent: action was not executed because approval was rejected",
        10,
        "REJECTED"
    )
    state["current_step"] = step
    state["total_tokens"] += 10
    state["status"] = "COMPLETED"
    update_usage(action["run_id"], 10)
    update_run(
        action["run_id"],
        "COMPLETED",
        state
    )
    daily_cost_alert()
    return {
        "message": "Agent: email not sent (rejected)",
        "status": "COMPLETED"
    }
