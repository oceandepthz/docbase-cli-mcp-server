import pytest
from pydantic import ValidationError

from docbase_mcp.models import UploadAttachmentInput


def test_upload_attachment_input_decodes_base64_content() -> None:
    params = UploadAttachmentInput(file_name="hello.txt", mime_type="text/plain", content="aGVsbG8=")

    assert params.content == b"hello"


def test_upload_attachment_input_rejects_directory_segments() -> None:
    with pytest.raises(ValidationError, match="file_name"):
        UploadAttachmentInput(file_name="../hello.txt", content="aGVsbG8=")
