import json
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from database import (
    init_db,
    get_connection
)
from agent import (
    start_agent,
    approve_action,
    reject_action
)
from cost_control import check_hourly_limit
from datetime import datetime, timezone
app = FastAPI(title="AI Agents Guardrails API")
@app.on_event("startup")
def startup():
    init_db()
class RunRequest(BaseModel):
    user_id: str
    task: str = "send_email"
@app.post("/run")
def run_agent(request: RunRequest):
    if not check_hourly_limit(request.user_id):
        raise HTTPException(
            status_code=429,
            detail="Hourly run limit exceeded. Maximum 5 runs allowed."
        )
    return start_agent(
        request.user_id,
        request.task
    )
@app.get("/pending-actions")
def get_pending_actions():
    conn = get_connection()
    actions = conn.execute("""
        SELECT * FROM pending_actions
        WHERE status = 'PENDING'
        ORDER BY created_at
    """).fetchall()
    for action in actions:
        expires_at = datetime.fromisoformat(
            action["expires_at"]
        )
        if datetime.now(timezone.utc) >= expires_at:
            conn.execute("""
                UPDATE pending_actions
                SET status = 'EXPIRED'
                WHERE id = ?
            """, (action["id"],))
    conn.commit()
    actions = conn.execute("""
        SELECT * FROM pending_actions
        WHERE status = 'PENDING'
        ORDER BY created_at
    """).fetchall()
    result = [dict(action) for action in actions]
    conn.close()
    for action in result:
        action["args"] = json.loads(action["args"])
    return result
@app.post("/pending-actions/{action_id}/approve")
def approve(action_id: int):
    result = approve_action(action_id)
    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )
    return result
@app.post("/pending-actions/{action_id}/reject")
def reject(action_id: int):
    result = reject_action(action_id)
    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )
    return result
@app.get("/runs/{run_id}")
def get_run_history(run_id: int):
    conn = get_connection()
    run = conn.execute("""
        SELECT * FROM runs WHERE id = ?
    """, (run_id,)).fetchone()
    if not run:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Run not found"
        )
    steps = conn.execute("""
        SELECT * FROM agent_steps
        WHERE run_id = ?
        ORDER BY step ASC, id ASC
    """, (run_id,)).fetchall()
    result = {
        "run": dict(run),
        "state": json.loads(run["state_json"]),
        "steps": [dict(step) for step in steps]
    }
    conn.close()
    return result
@app.get("/usage")
def get_usage():
    conn = get_connection()
    result = conn.execute("""
        SELECT
            user_id,
            COUNT(*) AS total_runs,
            SUM(total_tokens) AS total_tokens,
            SUM(total_cost) AS total_cost
        FROM runs
        GROUP BY user_id
    """).fetchall()
    total = conn.execute("""
        SELECT
            SUM(total_tokens) AS tokens,
            SUM(total_cost) AS cost
        FROM runs
    """).fetchone()
    conn.close()
    return {
        "users": [dict(row) for row in result],
        "total_tokens": total["tokens"] or 0,
        "total_cost": total["cost"] or 0
    }
@app.post("/runs/{run_id}/cancel")
def cancel_run(run_id: int):
    conn = get_connection()
    run = conn.execute("""
        SELECT * FROM runs WHERE id = ?
    """, (run_id,)).fetchone()
    if not run:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Run not found"
        )
    if run["status"] not in ["RUNNING", "PAUSED"]:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail="Run cannot be cancelled"
        )
    state = json.loads(run["state_json"])
    state["status"] = "CANCELLED"
    conn.execute("""
        UPDATE runs
        SET status = 'CANCELLED',
            state_json = ?
        WHERE id = ?
    """, (json.dumps(state), run_id))
    conn.execute("""
        UPDATE pending_actions
        SET status = 'REJECTED'
        WHERE run_id = ?
        AND status = 'PENDING'
    """, (run_id,))
    conn.commit()
    conn.close()
    return {
        "run_id": run_id,
        "status": "CANCELLED"
    }
