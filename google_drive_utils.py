"""Small Google Drive file helpers used by the free-tier deployment."""
import io
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload

load_dotenv()
DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"


def _service():
    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    if not creds_path or not os.path.isfile(creds_path):
        raise RuntimeError("Google Drive credentials are not configured.")
    credentials = service_account.Credentials.from_service_account_file(
        creds_path, scopes=[DRIVE_SCOPE]
    )
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def download_file_from_google_drive(file_id, destination):
    if not file_id:
        raise RuntimeError("A Google Drive file ID is not configured.")
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    service = _service()
    media_request = service.files().get_media(fileId=file_id)
    buffer = io.BytesIO()
    downloader = MediaIoBaseDownload(buffer, media_request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    fd, temp_name = tempfile.mkstemp(prefix=destination.name + ".", suffix=".tmp", dir=str(destination.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(buffer.getbuffer())
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, destination)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def upload_file_to_google_drive(file_id, file_path):
    if not file_id:
        raise RuntimeError("A Google Drive file ID is not configured.")
    if not os.path.isfile(file_path):
        raise FileNotFoundError("The database file to upload does not exist.")
    service = _service()
    media = MediaFileUpload(file_path, mimetype="application/octet-stream", resumable=True)
    return service.files().update(fileId=file_id, media_body=media).execute()
