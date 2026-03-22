# Google Sheets MCP Server

A Model Context Protocol (MCP) server that connects Claude AI directly to Google Sheets.
Claude can read rows, add new leads, search by any column, update existing rows, and inspect sheet structure — all by talking to you naturally.

---

## What Claude Can Do

| What you say to Claude | Tool used |
|---|---|
| "Show me all rows in my sheet" | `read_sheet` |
| "Add this lead: Name=Alice, Email=alice@x.com, City=Mumbai" | `write_row` |
| "Find all leads from Mumbai" | `search_rows` |
| "Update row 3 — change Status to Closed" | `update_row` |
| "What sheets exist in this spreadsheet?" | `get_sheet_info` |

---

## 5 MCP Tools

### `read_sheet(spreadsheet_id, range)`
Reads a range and returns every row as a JSON object. Row 1 is treated as column headers.

**Example:**
```
spreadsheet_id: "1BxiMVs0XRA..."
range: "Contacts!A1:G100"
```

---

### `write_row(spreadsheet_id, sheet_name, row_data)`
Appends a new row. Column order is auto-detected from your header row.

**Example:**
```
sheet_name: "Contacts"
row_data: '{"Name": "Bob", "Email": "bob@x.com", "City": "Delhi", "Status": "New"}'
```

---

### `search_rows(spreadsheet_id, sheet_name, column, value)`
Returns all rows where a column matches the value (case-insensitive).

**Example:**
```
column: "City"
value: "Mumbai"
```

---

### `update_row(spreadsheet_id, sheet_name, row_index, new_data)`
Updates an existing row. Only the columns you specify are changed; all others are preserved.
`row_index=1` = first data row (not counting the header).

**Example:**
```
row_index: 2
new_data: '{"Status": "Closed", "Notes": "Deal signed"}'
```

---

### `get_sheet_info(spreadsheet_id)`
Returns all sheet (tab) names with their row and column counts.

---

## Prerequisites

- Python 3.10 or higher
- A Google Cloud project with the **Google Sheets API** enabled
- A **service account** with a downloaded JSON key file
- Your spreadsheet shared with the service account email

---

## Setup — Step by Step

### Step 1: Create a virtual environment

```bash
cd "e:\MCP SERVERS\google-sheets-mcp"
python -m venv .venv

# Activate (Windows)
.venv\Scripts\activate

# Activate (Mac/Linux)
source .venv/bin/activate
```

### Step 2: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 3: Create a Google Cloud service account

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create or select a project
3. Go to **APIs & Services → Library** → search for **Google Sheets API** → Enable it
4. Go to **APIs & Services → Credentials → Create Credentials → Service Account**
5. Give it a name (e.g., `sheets-mcp`) → click **Done**
6. Click on the service account → **Keys** tab → **Add Key → Create new key → JSON**
7. Save the downloaded `.json` file somewhere safe, e.g.:
   `e:\MCP SERVERS\keys\sheets-key.json`

### Step 4: Share your spreadsheet with the service account

1. Open your Google Sheet
2. Click **Share**
3. Add the service account email (found in the JSON file as `"client_email"`)
4. Give it **Editor** access → click **Send**

### Step 5: Configure your environment

```bash
copy .env.example .env
```

Edit `.env` and set:

```dotenv
GOOGLE_SERVICE_ACCOUNT_FILE=e:\MCP SERVERS\keys\sheets-key.json
```

### Step 6: Register with Claude Desktop

Find your Claude Desktop config file:
- **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`
- **Mac:** `~/Library/Application Support/Claude/claude_desktop_config.json`

Add this block inside `"mcpServers"`:

```json
{
  "mcpServers": {
    "google-sheets": {
      "command": "python",
      "args": ["e:\\MCP SERVERS\\google-sheets-mcp\\server.py"],
      "env": {
        "GOOGLE_SERVICE_ACCOUNT_FILE": "e:\\MCP SERVERS\\keys\\sheets-key.json"
      }
    }
  }
}
```

Restart Claude Desktop. You will see the Google Sheets tools available in the tool selector.

---

## Testing

### Run unit tests (no credentials needed)

```bash
python -m pytest test_server.py -v
```

All 16 tests mock the Google API — no real sheet or key file needed.

### Quick live test

Once you have real credentials and a spreadsheet:

```bash
python -c "
from dotenv import load_dotenv; load_dotenv()
from tools.sheet_tools import read_sheet, get_sheet_info
print(get_sheet_info('YOUR_SPREADSHEET_ID'))
"
```

---

## How to Find Your Spreadsheet ID

Open your Google Sheet. The URL looks like:

```
https://docs.google.com/spreadsheets/d/16XWUhPBHF764_491tbl-doTsgm4dqVwBlgcBfJDzwNY/edit
```

The long string between `/d/` and `/edit` is your `spreadsheet_id`.

---

## Project Structure

```
google-sheets-mcp/
├── server.py                  # MCP server entry point (FastMCP + stdio)
├── auth/
│   ├── __init__.py
│   └── google_auth.py         # Service account auth + cached service object
├── tools/
│   ├── __init__.py
│   └── sheet_tools.py         # All 5 @mcp.tool() implementations
├── .env                       # Your local config (git-ignored)
├── .env.example               # Template
├── .gitignore
├── requirements.txt
├── README.md
├── test_server.py             # Full unit test suite (no real API calls)
└── demo_sheet_structure.json  # Example CRM sheet layout + tool call examples
```

---

## Security Notes

- **Never commit** your `.env` file or service account JSON key. Both are in `.gitignore`.
- Grant the service account **Editor** access only to specific spreadsheets — not broad Drive access.
- If you only need to read data, change the scope in `auth/google_auth.py` to:
  `https://www.googleapis.com/auth/spreadsheets.readonly`

---

## Troubleshooting

| Problem | Solution |
|---|---|
| `GOOGLE_SERVICE_ACCOUNT_FILE environment variable is not set` | Make sure `.env` exists and has the variable set |
| `Service account key file not found` | Check the path in `.env` — use an absolute path |
| `The caller does not have permission` (403) | Share the spreadsheet with the service account email |
| `Requested entity was not found` (404) | Double-check the `spreadsheet_id` — copy it from the URL |
| Claude Desktop doesn't show the tools | Restart Claude Desktop after editing `claude_desktop_config.json` |
