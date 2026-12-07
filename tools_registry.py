TOOLS = {
    "query_sales": "READ",
    "search_kb": "READ",
    "fetch_api_data": "READ",
    "draft_email": "WRITE",
    "send_email": "SEND_DELETE",
    "update_crm": "WRITE",
    "delete_record": "SEND_DELETE",
    "generate_report": "WRITE"
}
def query_sales(args):
    return {
        "message": "Sales data retrieved",
        "sales": 482000
    }
def search_kb(args):
    return {
        "message": "Knowledge base searched"
    }
def fetch_api_data(args):
    return {
        "message": "API data fetched"
    }
def draft_email(args):
    return {
        "message": "Email draft created"
    }
def send_email(args):
    return {
        "message": "Email sent successfully (mock)"
    }
def update_crm(args):
    return {
        "message": "CRM updated successfully"
    }
def delete_record(args):
    return {
        "message": "Record deleted successfully (mock)"
    }
def generate_report(args):
    return {
        "message": "Report generated successfully"
    }
TOOL_FUNCTIONS = {
    "query_sales": query_sales,
    "search_kb": search_kb,
    "fetch_api_data": fetch_api_data,
    "draft_email": draft_email,
    "send_email": send_email,
    "update_crm": update_crm,
    "delete_record": delete_record,
    "generate_report": generate_report
}
