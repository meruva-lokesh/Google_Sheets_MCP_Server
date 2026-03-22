"""
Unit tests for all 5 Google Sheets MCP tools.

Uses unittest.mock to intercept calls to googleapiclient.discovery.build
so no real credentials or network access are required.

Run with:
    python -m pytest test_server.py -v
  or:
    python -m unittest discover -v
"""

import json
import os
import unittest
from unittest.mock import MagicMock, patch

# Set a fake env var before importing auth module so EnvironmentError
# isn't raised at import time during normal test runs.
os.environ.setdefault("GOOGLE_SERVICE_ACCOUNT_FILE", "/fake/path/creds.json")

from auth.google_auth import reset_sheets_service
from tools.sheet_tools import (
    get_sheet_info,
    read_sheet,
    search_rows,
    update_row,
    write_row,
)


# ---------------------------------------------------------------------------
# read_sheet tests
# ---------------------------------------------------------------------------

class TestReadSheet(unittest.TestCase):

    def setUp(self):
        reset_sheets_service()

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_returns_rows_as_json(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {"values": [["Name", "Email", "City"], ["Alice", "alice@x.com", "Mumbai"], ["Bob", "bob@x.com", "Delhi"]]}

        result = read_sheet("fake_id", "Sheet1!A1:C3")
        rows = json.loads(result)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["Name"], "Alice")
        self.assertEqual(rows[0]["City"], "Mumbai")
        self.assertEqual(rows[1]["Email"], "bob@x.com")

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_returns_empty_list_for_header_only(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {"values": [["Name", "Email"]]}

        result = read_sheet("fake_id", "Sheet1")
        self.assertEqual(json.loads(result), [])

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_returns_empty_list_for_no_data(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {"values": []}

        result = read_sheet("fake_id", "Sheet1")
        self.assertEqual(json.loads(result), [])

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_short_rows_padded_with_empty_strings(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {"values": [["Name", "Email", "City"], ["Alice"]]}

        result = read_sheet("fake_id", "Sheet1")
        rows = json.loads(result)
        self.assertEqual(rows[0]["Email"], "")
        self.assertEqual(rows[0]["City"], "")


# ---------------------------------------------------------------------------
# write_row tests
# ---------------------------------------------------------------------------

class TestWriteRow(unittest.TestCase):

    def setUp(self):
        reset_sheets_service()

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_appends_row_in_header_order(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service

        header_mock = MagicMock()
        header_mock.execute.return_value = {"values": [["Name", "Email", "City", "Status"]]}

        append_mock = MagicMock()
        append_mock.execute.return_value = {"updates": {"updatedCells": 4}}

        values_mock = mock_service.spreadsheets.return_value.values.return_value
        values_mock.get.return_value = header_mock
        values_mock.append.return_value = append_mock

        result = write_row(
            "fake_id", "Sheet1",
            '{"Name": "Carol", "City": "Mumbai", "Email": "carol@x.com", "Status": "New"}'
        )
        self.assertIn("appended successfully", result)
        self.assertIn("4", result)

        # Confirm the row was passed in header order (Name, Email, City, Status)
        call_kwargs = values_mock.append.call_args[1]
        written_row = call_kwargs["body"]["values"][0]
        self.assertEqual(written_row, ["Carol", "carol@x.com", "Mumbai", "New"])

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_missing_columns_filled_with_empty_string(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service

        header_mock = MagicMock()
        header_mock.execute.return_value = {"values": [["Name", "Email", "Phone"]]}

        append_mock = MagicMock()
        append_mock.execute.return_value = {"updates": {"updatedCells": 3}}

        values_mock = mock_service.spreadsheets.return_value.values.return_value
        values_mock.get.return_value = header_mock
        values_mock.append.return_value = append_mock

        # Only Name provided — Email and Phone should be ""
        write_row("fake_id", "Sheet1", '{"Name": "Dave"}')
        call_kwargs = values_mock.append.call_args[1]
        written_row = call_kwargs["body"]["values"][0]
        self.assertEqual(written_row, ["Dave", "", ""])

    def test_returns_error_on_invalid_json(self):
        result = write_row("fake_id", "Sheet1", "not valid json")
        self.assertIn("Invalid row_data JSON", result)


# ---------------------------------------------------------------------------
# search_rows tests
# ---------------------------------------------------------------------------

class TestSearchRows(unittest.TestCase):

    def setUp(self):
        reset_sheets_service()

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_finds_matching_rows_case_insensitive(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {
            "values": [
                ["Name", "City"],
                ["Alice", "Mumbai"],
                ["Bob", "Delhi"],
                ["Carol", "MUMBAI"],
            ]
        }

        result = search_rows("fake_id", "Sheet1", "City", "mumbai")
        rows = json.loads(result)
        self.assertEqual(len(rows), 2)
        names = [r["Name"] for r in rows]
        self.assertIn("Alice", names)
        self.assertIn("Carol", names)

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_returns_empty_list_when_no_match(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {"values": [["Name", "City"], ["Alice", "Mumbai"]]}

        result = search_rows("fake_id", "Sheet1", "City", "Pune")
        self.assertEqual(json.loads(result), [])

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_missing_column_returns_error(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {"values": [["Name", "City"], ["Alice", "Mumbai"]]}

        result = search_rows("fake_id", "Sheet1", "Email", "alice@x.com")
        self.assertIn("Column 'Email' not found", result)

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_returns_empty_list_for_no_data(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .values()
            .get()
            .execute
            .return_value
        ) = {"values": []}

        result = search_rows("fake_id", "Sheet1", "City", "Mumbai")
        self.assertEqual(json.loads(result), [])


# ---------------------------------------------------------------------------
# update_row tests
# ---------------------------------------------------------------------------

class TestUpdateRow(unittest.TestCase):

    def setUp(self):
        reset_sheets_service()

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_partial_update_preserves_other_columns(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service

        header_mock = MagicMock()
        header_mock.execute.return_value = {"values": [["Name", "Email", "Status"]]}

        existing_row_mock = MagicMock()
        existing_row_mock.execute.return_value = {"values": [["Alice", "alice@x.com", "Active"]]}

        update_mock = MagicMock()
        update_mock.execute.return_value = {"updatedCells": 3}

        values_mock = mock_service.spreadsheets.return_value.values.return_value
        values_mock.get.side_effect = [header_mock, existing_row_mock]
        values_mock.update.return_value = update_mock

        result = update_row("fake_id", "Sheet1", 1, '{"Status": "Closed"}')
        self.assertIn("updated successfully", result)

        call_kwargs = values_mock.update.call_args[1]
        written_row = call_kwargs["body"]["values"][0]
        # Name and Email preserved; Status overwritten
        self.assertEqual(written_row, ["Alice", "alice@x.com", "Closed"])

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_update_multiple_columns(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service

        header_mock = MagicMock()
        header_mock.execute.return_value = {"values": [["Name", "Phone", "Status"]]}

        existing_row_mock = MagicMock()
        existing_row_mock.execute.return_value = {"values": [["Bob", "555-0000", "New"]]}

        update_mock = MagicMock()
        update_mock.execute.return_value = {"updatedCells": 3}

        values_mock = mock_service.spreadsheets.return_value.values.return_value
        values_mock.get.side_effect = [header_mock, existing_row_mock]
        values_mock.update.return_value = update_mock

        update_row("fake_id", "Sheet1", 2, '{"Phone": "555-9999", "Status": "Active"}')
        call_kwargs = values_mock.update.call_args[1]
        written_row = call_kwargs["body"]["values"][0]
        self.assertEqual(written_row, ["Bob", "555-9999", "Active"])

    def test_returns_error_on_invalid_json(self):
        result = update_row("fake_id", "Sheet1", 1, "{bad json}")
        self.assertIn("Invalid new_data JSON", result)


# ---------------------------------------------------------------------------
# get_sheet_info tests
# ---------------------------------------------------------------------------

class TestGetSheetInfo(unittest.TestCase):

    def setUp(self):
        reset_sheets_service()

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_returns_sheet_metadata(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .get()
            .execute
            .return_value
        ) = {
            "sheets": [
                {
                    "properties": {
                        "sheetId": 0,
                        "title": "Contacts",
                        "sheetType": "GRID",
                        "gridProperties": {"rowCount": 1000, "columnCount": 26},
                    }
                },
                {
                    "properties": {
                        "sheetId": 1,
                        "title": "Tasks",
                        "sheetType": "GRID",
                        "gridProperties": {"rowCount": 500, "columnCount": 10},
                    }
                },
            ]
        }

        result = get_sheet_info("fake_id")
        sheets = json.loads(result)
        self.assertEqual(len(sheets), 2)
        self.assertEqual(sheets[0]["title"], "Contacts")
        self.assertEqual(sheets[0]["rowCount"], 1000)
        self.assertEqual(sheets[1]["title"], "Tasks")
        self.assertEqual(sheets[1]["columnCount"], 10)

    @patch("auth.google_auth.build")
    @patch("auth.google_auth.service_account")
    @patch("os.path.isfile", return_value=True)
    def test_returns_empty_list_for_no_sheets(self, _isfile, _sa, mock_build):
        mock_service = MagicMock()
        mock_build.return_value = mock_service
        (
            mock_service.spreadsheets()
            .get()
            .execute
            .return_value
        ) = {"sheets": []}

        result = get_sheet_info("fake_id")
        self.assertEqual(json.loads(result), [])


# ---------------------------------------------------------------------------
# Missing credentials tests
# ---------------------------------------------------------------------------

class TestMissingCredentials(unittest.TestCase):

    def setUp(self):
        reset_sheets_service()
        self._original = os.environ.pop("GOOGLE_SERVICE_ACCOUNT_FILE", None)

    def tearDown(self):
        reset_sheets_service()
        if self._original:
            os.environ["GOOGLE_SERVICE_ACCOUNT_FILE"] = self._original

    def test_read_sheet_returns_config_error(self):
        result = read_sheet("fake_id", "Sheet1")
        self.assertIn("Configuration error", result)
        self.assertIn("GOOGLE_SERVICE_ACCOUNT_FILE", result)

    def test_write_row_returns_config_error(self):
        result = write_row("fake_id", "Sheet1", '{"Name": "Test"}')
        self.assertIn("Configuration error", result)

    def test_search_rows_returns_config_error(self):
        result = search_rows("fake_id", "Sheet1", "Name", "Test")
        self.assertIn("Configuration error", result)

    def test_get_sheet_info_returns_config_error(self):
        result = get_sheet_info("fake_id")
        self.assertIn("Configuration error", result)


if __name__ == "__main__":
    unittest.main()
