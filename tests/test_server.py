from pathlib import Path
from types import SimpleNamespace

import pytest
from mcp.server.transport_security import TransportSecurityMiddleware
from mcp.types import BlobResourceContents, CallToolResult, EmbeddedResource, ImageContent

import docbase_mcp.server as server
from docbase_mcp.commands import build_delete_post_command, build_list_tags_command
from docbase_mcp.models import (
    DocBaseCommandResult,
    DownloadAttachmentInput,
    GetPostInput,
    UploadAttachmentInput,
)
from docbase_mcp.server import RuntimeOptions, configure_runtime, parse_runtime_options


def test_parse_runtime_options_defaults_to_stdio() -> None:
    options = parse_runtime_options([], {})

    assert options == RuntimeOptions(
        transport="stdio",
        host="127.0.0.1",
        port=8000,
        allowed_hosts=(),
        allowed_origins=(),
        disable_dns_rebinding_protection=False,
    )


def test_parse_runtime_options_reads_http_env_defaults() -> None:
    options = parse_runtime_options(
        [],
        {
            "DOCBASE_MCP_TRANSPORT": "streamable-http",
            "DOCBASE_MCP_HOST": "0.0.0.0",
            "DOCBASE_MCP_PORT": "9000",
            "DOCBASE_MCP_ALLOWED_HOSTS": "docbase-mcp:*,librechat-mcp:*",
            "DOCBASE_MCP_ALLOWED_ORIGINS": "http://librechat:3080",
        },
    )

    assert options == RuntimeOptions(
        transport="streamable-http",
        host="0.0.0.0",
        port=9000,
        allowed_hosts=("docbase-mcp:*", "librechat-mcp:*"),
        allowed_origins=("http://librechat:3080",),
        disable_dns_rebinding_protection=False,
    )


def test_configure_runtime_updates_server_settings() -> None:
    fake_server = SimpleNamespace(
        settings=SimpleNamespace(host="127.0.0.1", port=8000, transport_security=None)
    )

    configure_runtime(
        fake_server,
        RuntimeOptions(
            transport="streamable-http",
            host="0.0.0.0",
            port=9100,
            allowed_hosts=("docbase-mcp:*",),
            allowed_origins=(),
            disable_dns_rebinding_protection=False,
        ),
    )

    assert fake_server.settings.host == "0.0.0.0"
    assert fake_server.settings.port == 9100
    assert fake_server.settings.transport_security.enable_dns_rebinding_protection is True
    assert "docbase-mcp:*" in fake_server.settings.transport_security.allowed_hosts
    assert "localhost:*" in fake_server.settings.transport_security.allowed_hosts

    middleware = TransportSecurityMiddleware(fake_server.settings.transport_security)

    assert middleware._validate_host("docbase-mcp:8025")


def test_parse_runtime_options_can_disable_dns_rebinding_protection() -> None:
    options = parse_runtime_options(
        [],
        {
            "DOCBASE_MCP_DISABLE_DNS_REBINDING_PROTECTION": "true",
        },
    )

    assert options.disable_dns_rebinding_protection is True


@pytest.mark.asyncio
async def test_docbase_list_tags_ignores_docbase_token_request_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}
    expected_result = object()

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            return expected_result

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(headers={"DOCBASE_TOKEN": "header-token"})
        )
    )

    result = await server.docbase_list_tags(ctx=ctx)

    assert result is expected_result
    assert captured_runner_args["command"] == build_list_tags_command()
    assert captured_runner_args["env_overrides"] is None


@pytest.mark.asyncio
async def test_docbase_list_tags_accepts_x_docbase_token_request_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            return {"ok": True}

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(headers={"x-docbase-token": "header-token"})
        )
    )

    await server.docbase_list_tags(ctx=ctx)

    assert captured_runner_args["command"] == build_list_tags_command()
    assert captured_runner_args["env_overrides"] == {"DOCBASE_TOKEN": "header-token"}


@pytest.mark.asyncio
async def test_docbase_list_tags_uses_x_docbase_token_header_when_both_are_present(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            return {"ok": True}

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(
                headers={
                    "DOCBASE_TOKEN": "ignored-token",
                    "x-docbase-token": "header-token",
                }
            )
        )
    )

    await server.docbase_list_tags(ctx=ctx)

    assert captured_runner_args["command"] == build_list_tags_command()
    assert captured_runner_args["env_overrides"] == {"DOCBASE_TOKEN": "header-token"}


@pytest.mark.asyncio
async def test_docbase_delete_post_uses_output_runner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_runner_args: dict[str, object] = {}

    class FakeRunner:
        async def run_output(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> object:
            captured_runner_args["command"] = command
            captured_runner_args["env_overrides"] = env_overrides
            return {"ok": True}

    monkeypatch.setattr(server, "runner", FakeRunner())
    ctx = SimpleNamespace(
        request_context=SimpleNamespace(
            request=SimpleNamespace(headers={"DOCBASE_TOKEN": "header-token"})
        )
    )

    await server.docbase_delete_post(GetPostInput(post_id=42), ctx=ctx)

    assert captured_runner_args["command"] == build_delete_post_command(GetPostInput(post_id=42))
    assert captured_runner_args["env_overrides"] is None


@pytest.mark.asyncio
async def test_docbase_upload_attachment_materializes_temp_file_and_cleans_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> DocBaseCommandResult:
            file_path = Path(command[3])
            captured["command"] = command
            captured["env_overrides"] = env_overrides
            captured["file_exists_during_call"] = file_path.exists()
            captured["file_contents"] = file_path.read_bytes()
            return DocBaseCommandResult(command=command, data={"ok": True})

    monkeypatch.setattr(server, "runner", FakeRunner())

    result = await server.docbase_upload_attachment(
        UploadAttachmentInput(
            file_name="hello.txt",
            mime_type="text/plain",
            content="aGVsbG8=",
        )
    )

    temp_path = Path(captured["command"][3])
    assert result.data == {"ok": True}
    assert captured["env_overrides"] is None
    assert captured["file_exists_during_call"] is True
    assert captured["file_contents"] == b"hello"
    assert temp_path.name == "hello.txt"
    assert not temp_path.exists()


@pytest.mark.asyncio
async def test_docbase_upload_attachment_cleans_up_temp_file_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Path] = {}

    class FakeRunner:
        async def run_json(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> DocBaseCommandResult:
            file_path = Path(command[3])
            captured["file_path"] = file_path
            raise RuntimeError("boom")

    monkeypatch.setattr(server, "runner", FakeRunner())

    with pytest.raises(RuntimeError, match="boom"):
        await server.docbase_upload_attachment(
            UploadAttachmentInput(file_name="hello.txt", content="aGVsbG8=")
        )

    assert not captured["file_path"].exists()


@pytest.mark.asyncio
async def test_docbase_download_attachment_returns_image_content_and_cleans_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeRunner:
        async def run_output(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> DocBaseCommandResult:
            output_path = Path(command[4])
            output_path.write_bytes(b"hello")
            captured["command"] = command
            captured["env_overrides"] = env_overrides
            captured["output_path"] = output_path
            return DocBaseCommandResult(command=command, data="saved")

    monkeypatch.setattr(server, "runner", FakeRunner())

    result = await server.docbase_download_attachment(DownloadAttachmentInput(attachment_id="abc123.png"))

    output_path = captured["output_path"]
    assert isinstance(result, CallToolResult)
    assert captured["env_overrides"] is None
    assert result.content == [
        ImageContent(
            type="image",
            data="aGVsbG8=",
            mimeType="image/png",
        )
    ]
    assert result.structuredContent == {
        "command": captured["command"],
        "attachment": {
            "attachment_id": "abc123.png",
            "file_name": "abc123.png",
            "mime_type": "image/png",
            "size_bytes": 5,
        },
    }
    assert not output_path.exists()


@pytest.mark.asyncio
async def test_docbase_download_attachment_returns_embedded_resource_for_non_images(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    class FakeRunner:
        async def run_output(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> DocBaseCommandResult:
            output_path = Path(command[4])
            output_path.write_bytes(b"hello")
            captured["command"] = command
            captured["output_path"] = output_path
            return DocBaseCommandResult(command=command, data="saved")

    monkeypatch.setattr(server, "runner", FakeRunner())

    result = await server.docbase_download_attachment(DownloadAttachmentInput(attachment_id="abc123.txt"))

    output_path = captured["output_path"]
    assert isinstance(result, CallToolResult)
    assert result.content == [
        EmbeddedResource(
            type="resource",
            resource=BlobResourceContents(
                uri="docbase://attachments/abc123.txt",
                mimeType="text/plain",
                blob="aGVsbG8=",
            ),
        )
    ]
    assert result.structuredContent == {
        "command": captured["command"],
        "attachment": {
            "attachment_id": "abc123.txt",
            "file_name": "abc123.txt",
            "mime_type": "text/plain",
            "size_bytes": 5,
        },
    }
    assert not output_path.exists()


@pytest.mark.asyncio
async def test_docbase_download_attachment_cleans_up_temp_file_on_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, Path] = {}

    class FakeRunner:
        async def run_output(
            self,
            command: list[str],
            *,
            env_overrides: dict[str, str] | None = None,
        ) -> DocBaseCommandResult:
            output_path = Path(command[4])
            output_path.write_bytes(b"partial")
            captured["output_path"] = output_path
            raise RuntimeError("boom")

    monkeypatch.setattr(server, "runner", FakeRunner())

    with pytest.raises(RuntimeError, match="boom"):
        await server.docbase_download_attachment(DownloadAttachmentInput(attachment_id="abc123.bin"))

    assert not captured["output_path"].exists()
