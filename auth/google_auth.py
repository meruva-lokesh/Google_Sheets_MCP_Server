"""
Google Sheets API v4 service account authentication helper.

Loads credentials from the JSON key file path stored in the
GOOGLE_SERVICE_ACCOUNT_FILE environment variable. The service
object is cached at module level after the first call to avoid
re-fetching the discovery document on every tool invocation.
"""

import os

from google.oauth2 import service_account
from googleapiclient.discovery import build

# Module-level cache — avoids rebuilding the service on every tool call
_sheets_service = None

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def get_sheets_service():
    """
    Return a cached Google Sheets API service object.

    Reads GOOGLE_SERVICE_ACCOUNT_FILE from the environment.
    Raises EnvironmentError if the variable is not set.
    Raises FileNotFoundError if the JSON key file does not exist.
    """
    global _sheets_service
    if _sheets_service is not None:
        return _sheets_service

    key_file = os.environ.get("GOOGLE_SERVICE_ACCOUNT_FILE")
    if not key_file:
        raise EnvironmentError(
            "GOOGLE_SERVICE_ACCOUNT_FILE environment variable is not set. "
            "Set it to the absolute path of your service account JSON key file."
        )
    if not os.path.isfile(key_file):
        raise FileNotFoundError(
            f"Service account key file not found: {key_file}"
        )

    creds = service_account.Credentials.from_service_account_file(
        key_file, scopes=SCOPES
    )
    _sheets_service = build("sheets", "v4", credentials=creds)
    return _sheets_service


def reset_sheets_service():
    """
    Clear the cached service object.

    Used in tests to inject a mock service without side effects.
    """
    global _sheets_service
    _sheets_service = None
