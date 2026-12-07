import re
from database import get_connection, get_time
def mask_pii(value):
    if value is None:
        return ""
    value = str(value)
    pattern = r'[\w.+-]+@[\w.-]+\.[a-zA-Z]{2,}'
    return re.sub(
        pattern,
        "[EMAIL_MASKED]",
        value
    )
def log_step(
    run_id,
    step,
    thought,
    action,
    action_input,
    observation,
    tokens,
    status
):
    conn = get_connection()
    conn.execute("""
        INSERT INTO agent_steps (
            run_id,
            timestamp,
            step,
            thought,
            action,
            action_input,
            observation,
            tokens,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        run_id,
        get_time(),
        step,
        mask_pii(thought),
        mask_pii(action),
        mask_pii(action_input),
        mask_pii(observation),
        tokens,
        status
    ))
    conn.commit()
    conn.close()
