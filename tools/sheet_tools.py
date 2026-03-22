"""
All 5 MCP tool implementations for the Google Sheets MCP server.

Tools:
  read_sheet      - Read a range and return rows as list of dicts
  write_row       - Append a new row from a dict
  search_rows     - Filter rows by column value (case-insensitive)
  update_row      - Overwrite a specific row by 1-based data-row index
  get_sheet_info  - Return sheet names and row/column counts
"""

import json

from googleapiclient.errors import HttpError
from mcp.server.fastmcp import FastMCP

from auth.google_auth import get_sheets_service

mcp = FastMCP("Google Sheets MCP Server")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _rows_to_dicts(values: list) -> list:
    """
    Convert a 2-D list of cell values into a list of dicts.

    Row 0 is treated as the header row; all subsequent rows become dicts
    keyed by the header values. Short rows are padded with empty strings.
    """
    if not values or len(values) < 2:
        return []
    headers = [str(h).strip() for h in values[0]]
    result = []
    for row in values[1:]:
        padded = row + [""] * (len(headers) - len(row))
        result.append(dict(zip(headers, padded)))
    return result


def _get_headers(service, spreadsheet_id: str, sheet_name: str) -> list:
    """
    Fetch only the first row of a sheet to use as column headers.

    Returns an empty list if the sheet has no data.
    """
    range_notation = f"{sheet_name}!1:1"
    result = (
        service.spreadsheets()
        .values()
        .get(spreadsheetId=spreadsheet_id, range=range_notation)
        .execute()
    )
    row = result.get("values", [[]])
    return [str(h).strip() for h in (row[0] if row else [])]


# ---------------------------------------------------------------------------
# Tool 1: read_sheet
# ---------------------------------------------------------------------------

@mcp.tool()
def read_sheet(spreadsheet_id: str, range: str) -> str:
    """
    Read a range from a Google Sheet and return rows as JSON.

    The first row of the range is treated as column headers.
    Subsequent rows are returned as a JSON array of objects.

    Args:
        spreadsheet_id: The ID of the spreadsheet (from the URL).
        range: A1 notation range, e.g. 'Sheet1!A1:D100' or just 'Sheet1'.

    Returns:
        JSON string containing a list of row dicts, or an error message.
    """
    try:
        service = get_sheets_service()
        result = (
            service.spreadsheets()
            .values()
            .get(spreadsheetId=spreadsheet_id, range=range)
            .execute()
        )
        values = result.get("values", [])
        rows = _rows_to_dicts(values)
        return json.dumps(rows, ensure_ascii=False, indent=2)
    except HttpError as e:
        return f"Google Sheets API error: {e.reason} (status {e.resp.status})"
    except EnvironmentError as e:
        return f"Configuration error: {e}"
    except Exception as e:
        return f"Unexpected error in read_sheet: {e}"


# ---------------------------------------------------------------------------
# Tool 2: write_row
# ---------------------------------------------------------------------------

@mcp.tool()
def write_row(spreadsheet_id: str, sheet_name: str, row_data: str) -> str:
    """
    Append a new row to a Google Sheet.

    Column order is determined by the existing header row (row 1).
    Columns not present in row_data are left blank.

    Args:
        spreadsheet_id: The ID of the spreadsheet.
        sheet_name: The name of the tab/sheet, e.g. 'Sheet1'.
        row_data: JSON object mapping column header names to values,
                  e.g. '{"Name": "Alice", "Email": "alice@example.com", "Status": "Active"}'.

    Returns:
        Success message with updated cell count, or an error message.
    """
    try:
        data: dict = json.loads(row_data)
        service = get_sheets_service()
        headers = _get_headers(service, spreadsheet_id, sheet_name)
        if not headers:
            return f"Error: Sheet '{sheet_name}' has no header row. Add column headers to row 1 first."
        new_row = [str(data.get(h, "")) for h in headers]
        body = {"values": [new_row]}
        result = (
            service.spreadsheets()
            .values()
            .append(
                spreadsheetId=spreadsheet_id,
                range=f"{sheet_name}!A1",
                valueInputOption="USER_ENTERED",
                insertDataOption="INSERT_ROWS",
                body=body,
            )
            .execute()
        )
        updated = result.get("updates", {}).get("updatedCells", 0)
        return f"Row appended successfully. {updated} cell(s) written."
    except json.JSONDecodeError as e:
        return f"Invalid row_data JSON: {e}"
    except HttpError as e:
        return f"Google Sheets API error: {e.reason} (status {e.resp.status})"
    except EnvironmentError as e:
        return f"Configuration error: {e}"
    except Exception as e:
        return f"Unexpected error in write_row: {e}"


# ---------------------------------------------------------------------------
# Tool 3: search_rows
# ---------------------------------------------------------------------------

@mcp.tool()
def search_rows(
    spreadsheet_id: str, sheet_name: str, column: str, value: str
) -> str:
    """
    Search a Google Sheet for rows where a column matches a value.

    The search is case-insensitive and trims whitespace before comparing.

    Args:
        spreadsheet_id: The ID of the spreadsheet.
        sheet_name: The name of the tab/sheet, e.g. 'Sheet1'.
        column: Header name of the column to search, e.g. 'City' or 'Status'.
        value: The value to match in that column, e.g. 'Mumbai' or 'Active'.

    Returns:
        JSON string containing a list of matching row dicts, or an error message.
    """
    try:
        service = get_sheets_service()
        result = (
            service.spreadsheets()
            .values()
            .get(
                spreadsheetId=spreadsheet_id,
                range=sheet_name,
            )
            .execute()
        )
        values = result.get("values", [])
        if not values or len(values) < 2:
            return json.dumps([])
        headers = [str(h).strip() for h in values[0]]
        if column not in headers:
            return f"Error: Column '{column}' not found. Available columns: {headers}"
        col_index = headers.index(column)
        matches = []
        for row in values[1:]:
            padded = row + [""] * (len(headers) - len(row))
            cell = str(padded[col_index]).strip().lower()
            if cell == value.strip().lower():
                matches.append(dict(zip(headers, padded)))
        return json.dumps(matches, ensure_ascii=False, indent=2)
    except HttpError as e:
        return f"Google Sheets API error: {e.reason} (status {e.resp.status})"
    except EnvironmentError as e:
        return f"Configuration error: {e}"
    except Exception as e:
        return f"Unexpected error in search_rows: {e}"


# ---------------------------------------------------------------------------
# Tool 4: update_row
# ---------------------------------------------------------------------------

@mcp.tool()
def update_row(
    spreadsheet_id: str,
    sheet_name: str,
    row_index: int,
    new_data: str,
) -> str:
    """
    Update an existing row in a Google Sheet by its 1-based row index.

    Row index 1 refers to the first data row (immediately after headers).
    Only columns present in new_data are overwritten; all other columns
    keep their existing values.

    Args:
        spreadsheet_id: The ID of the spreadsheet.
        sheet_name: The name of the tab/sheet, e.g. 'Sheet1'.
        row_index: 1-based index of the data row to update (not counting
                   the header). Row 1 = first data row, row 2 = second, etc.
        new_data: JSON object with column names and their new values,
                  e.g. '{"Status": "Closed", "Phone": "555-9999"}'.

    Returns:
        Success message with updated cell count, or an error message.
    """
    try:
        data: dict = json.loads(new_data)
        service = get_sheets_service()

        # Actual spreadsheet row = row_index + 1 (header occupies row 1)
        actual_row = row_index + 1
        headers = _get_headers(service, spreadsheet_id, sheet_name)
        if not headers:
            return f"Error: Sheet '{sheet_name}' has no header row."

        # Fetch the existing row to preserve values not in new_data
        existing_range = f"{sheet_name}!{actual_row}:{actual_row}"
        existing_result = (
            service.spreadsheets()
            .values()
            .get(spreadsheetId=spreadsheet_id, range=existing_range)
            .execute()
        )
        existing_values = existing_result.get("values", [[]])
        existing_row = existing_values[0] if existing_values else []
        padded_existing = existing_row + [""] * (len(headers) - len(existing_row))

        # Merge: existing values overridden only by keys present in new_data
        merged = list(padded_existing)
        for col, val in data.items():
            if col in headers:
                merged[headers.index(col)] = str(val)

        body = {"values": [merged]}
        result = (
            service.spreadsheets()
            .values()
            .update(
                spreadsheetId=spreadsheet_id,
                range=f"{sheet_name}!A{actual_row}",
                valueInputOption="USER_ENTERED",
                body=body,
            )
            .execute()
        )
        updated = result.get("updatedCells", 0)
        return f"Row {row_index} updated successfully. {updated} cell(s) written."
    except json.JSONDecodeError as e:
        return f"Invalid new_data JSON: {e}"
    except HttpError as e:
        return f"Google Sheets API error: {e.reason} (status {e.resp.status})"
    except EnvironmentError as e:
        return f"Configuration error: {e}"
    except Exception as e:
        return f"Unexpected error in update_row: {e}"


# ---------------------------------------------------------------------------
# Tool 5: get_sheet_info
# ---------------------------------------------------------------------------

@mcp.tool()
def get_sheet_info(spreadsheet_id: str) -> str:
    """
    Retrieve metadata about all sheets (tabs) in a spreadsheet.

    Returns the title, sheetId, sheet type, row count, and column count
    for every tab in the spreadsheet.

    Args:
        spreadsheet_id: The ID of the spreadsheet (from the URL).

    Returns:
        JSON string containing a list of sheet info dicts, or an error message.
    """
    try:
        service = get_sheets_service()
        result = (
            service.spreadsheets()
            .get(
                spreadsheetId=spreadsheet_id,
                fields="sheets(properties(sheetId,title,sheetType,gridProperties))",
            )
            .execute()
        )
        sheets = []
        for sheet in result.get("sheets", []):
            props = sheet.get("properties", {})
            grid = props.get("gridProperties", {})
            sheets.append(
                {
                    "title": props.get("title", ""),
                    "sheetId": props.get("sheetId"),
                    "sheetType": props.get("sheetType", "GRID"),
                    "rowCount": grid.get("rowCount", 0),
                    "columnCount": grid.get("columnCount", 0),
                }
            )
        return json.dumps(sheets, ensure_ascii=False, indent=2)
    except HttpError as e:
        return f"Google Sheets API error: {e.reason} (status {e.resp.status})"
    except EnvironmentError as e:
        return f"Configuration error: {e}"
    except Exception as e:
        return f"Unexpected error in get_sheet_info: {e}"
