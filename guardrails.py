from tools_registry import TOOLS, TOOL_FUNCTIONS
from audit import log_step
def execute_tool(
    tool,
    args,
    approved=False,
    run_id=None,
    step=1
):
    try:
        if tool not in TOOLS:
            raise ValueError("Tool not found")
        risk = TOOLS[tool]
        if risk == "SEND_DELETE" and approved is not True:
            raise PermissionError(
                "Human approval required for this tool"
            )
        result = TOOL_FUNCTIONS[tool](args)
        if risk == "WRITE":
            print("Notification: WRITE action executed")
        return result
    except Exception as error:
        if run_id is not None:
            log_step(
                run_id,
                step,
                "Tool execution blocked",
                tool,
                args,
                str(error),
                0,
                "BLOCKED"
            )
        raise
