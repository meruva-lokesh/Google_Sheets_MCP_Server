"""
Google Sheets MCP Server entry point.

Loads .env environment variables, then starts the FastMCP server
over stdio transport so it can be used by Claude Desktop or any
other MCP-compatible client.

Usage:
    python server.py
"""

from dotenv import load_dotenv

# IMPORTANT: load_dotenv() must be called before importing tools,
# so that GOOGLE_SERVICE_ACCOUNT_FILE is available in os.environ
# when get_sheets_service() is first called.
load_dotenv()

from tools.sheet_tools import mcp  # noqa: E402


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
