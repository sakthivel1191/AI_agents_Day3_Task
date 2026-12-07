from database import get_connection, get_time
from datetime import datetime, timedelta, timezone
MAX_TOKENS = 1000
MAX_STEPS = 15
MAX_RUNS_PER_HOUR = 5
COST_PER_1000_TOKENS = 0.001
DAILY_COST_LIMIT = 0.01
def check_hourly_limit(user_id):
    conn = get_connection()
    one_hour_ago = (
        datetime.now(timezone.utc) - timedelta(hours=1)
    ).isoformat()
    result = conn.execute("""
        SELECT COUNT(*) AS total
        FROM runs
        WHERE user_id = ?
        AND created_at >= ?
    """, (user_id, one_hour_ago)).fetchone()
    conn.close()
    if result["total"] >= MAX_RUNS_PER_HOUR:
        return False
    return True
def calculate_cost(tokens):
    return (tokens / 1000) * COST_PER_1000_TOKENS
def update_usage(run_id, tokens):
    cost = calculate_cost(tokens)
    conn = get_connection()
    conn.execute("""
        UPDATE runs
        SET total_tokens = total_tokens + ?,
            total_cost = total_cost + ?,
            updated_at = ?
        WHERE id = ?
    """, (
        tokens,
        cost,
        get_time(),
        run_id
    ))
    conn.commit()
    conn.close()
    return cost
def check_token_limit(current_tokens, new_tokens):
    return current_tokens + new_tokens <= MAX_TOKENS
def check_step_limit(step):
    return step <= MAX_STEPS
def daily_cost_alert():
    conn = get_connection()
    today = datetime.now(timezone.utc).date().isoformat()
    result = conn.execute("""
        SELECT SUM(total_cost) AS total
        FROM runs
        WHERE substr(created_at, 1, 10) = ?
    """, (today,)).fetchone()
    conn.close()
    total = result["total"] or 0
    if total >= DAILY_COST_LIMIT:
        print("ALERT: Daily AI cost limit exceeded")
    return total
