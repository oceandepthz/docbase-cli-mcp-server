from __future__ import annotations

import argparse
import base64
import mimetypes
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

from mcp.server.fastmcp import Context, FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import BlobResourceContents, CallToolResult, EmbeddedResource, ImageContent

from .commands import (
    build_add_group_users_command,
    build_archive_post_command,
    build_create_comment_command,
    build_create_good_job_command,
    build_create_group_command,
    build_create_post_command,
    build_delete_comment_command,
    build_delete_good_job_command,
    build_delete_post_command,
    build_delete_user_command,
    build_download_attachment_command,
    build_get_current_user_profile_command,
    build_get_group_command,
    build_get_post_command,
    build_get_user_groups_command,
    build_list_comments_command,
    build_list_good_jobs_command,
    build_list_tags_command,
    build_remove_group_users_command,
    build_search_groups_command,
    build_search_posts_command,
    build_search_users_command,
    build_unarchive_post_command,
    build_update_post_command,
    build_upload_attachment_command,
)
from .models import (
    CreateCommentInput,
    CreateGoodJobInput,
    CreateGroupInput,
    CreatePostInput,
    DeleteCommentInput,
    DeleteGoodJobInput,
    DeleteUserInput,
    DownloadAttachmentInput,
    DownloadedAttachmentMetadata,
    DocBaseCommandResult,
    GetGroupInput,
    GetPostInput,
    GetUserGroupsInput,
    ListCommentsInput,
    ListGoodJobsInput,
    ModifyGroupUsersInput,
    SearchGroupsInput,
    SearchPostsInput,
    SearchUsersInput,
    UpdatePostInput,
    UploadAttachmentInput,
)
from .runner import DocBaseCliRunner

mcp = FastMCP("docbase_mcp", json_response=True)
runner = DocBaseCliRunner()

TransportName = Literal["stdio", "streamable-http"]
_DEFAULT_HTTP_HOST = "127.0.0.1"
_DEFAULT_HTTP_PORT = 8000
_LOCAL_ALLOWED_HOSTS = ("127.0.0.1:*", "localhost:*", "[::1]:*")
_LOCAL_ALLOWED_ORIGINS = ("http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*")
_DOCBASE_TOKEN_HEADER_NAMES = ("X-DOCBASE-TOKEN",)


@dataclass(frozen=True)
class RuntimeOptions:
    transport: TransportName
    host: str
    port: int
    allowed_hosts: tuple[str, ...]
    allowed_origins: tuple[str, ...]
    disable_dns_rebinding_protection: bool


def _get_default_transport(environ: Mapping[str, str]) -> TransportName:
    raw_transport = environ.get("DOCBASE_MCP_TRANSPORT", "stdio").strip().lower()
    if raw_transport not in {"stdio", "streamable-http"}:
        raise ValueError("DOCBASE_MCP_TRANSPORT must be either 'stdio' or 'streamable-http'.")
    return cast(TransportName, raw_transport)


def _get_default_port(environ: Mapping[str, str]) -> int:
    raw_port = environ.get("DOCBASE_MCP_PORT")
    if raw_port is None or not raw_port.strip():
        return _DEFAULT_HTTP_PORT
    try:
        return int(raw_port)
    except ValueError as error:
        raise ValueError("DOCBASE_MCP_PORT must be an integer.") from error


def _split_csv_values(raw_values: Sequence[str]) -> tuple[str, ...]:
    values: list[str] = []
    for raw_value in raw_values:
        for value in raw_value.split(","):
            normalized = value.strip()
            if normalized and normalized not in values:
                values.append(normalized)
    return tuple(values)


def _get_env_list(environ: Mapping[str, str], variable_name: str) -> tuple[str, ...]:
    raw_value = environ.get(variable_name, "")
    if not raw_value.strip():
        return ()
    return _split_csv_values((raw_value,))


def _get_env_flag(environ: Mapping[str, str], variable_name: str) -> bool:
    raw_value = environ.get(variable_name, "")
    return raw_value.strip().lower() in {"1", "true", "yes", "on"}


def _merge_list_values(
    cli_values: Sequence[str] | None,
    env_values: Sequence[str],
) -> tuple[str, ...]:
    merged = list(env_values)
    if cli_values:
        for value in _split_csv_values(cli_values):
            if value not in merged:
                merged.append(value)
    return tuple(merged)


def _build_transport_security(options: RuntimeOptions) -> TransportSecuritySettings:
    if options.disable_dns_rebinding_protection:
        return TransportSecuritySettings(enable_dns_rebinding_protection=False)

    allowed_hosts = list(options.allowed_hosts)
    allowed_origins = list(options.allowed_origins)

    for allowed_host in _LOCAL_ALLOWED_HOSTS:
        if allowed_host not in allowed_hosts:
            allowed_hosts.append(allowed_host)

    for allowed_origin in _LOCAL_ALLOWED_ORIGINS:
        if allowed_origin not in allowed_origins:
            allowed_origins.append(allowed_origin)

    return TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=allowed_hosts,
        allowed_origins=allowed_origins,
    )


def parse_runtime_options(
    argv: Sequence[str] | None = None,
    environ: Mapping[str, str] | None = None,
) -> RuntimeOptions:
    effective_environ = os.environ if environ is None else environ
    parser = argparse.ArgumentParser(
        prog="docbase-mcp",
        description="Run the DocBase MCP server over stdio or streamable HTTP.",
    )
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default=_get_default_transport(effective_environ),
        help="Transport to use. Defaults to DOCBASE_MCP_TRANSPORT or stdio.",
    )
    parser.add_argument(
        "--host",
        default=effective_environ.get("DOCBASE_MCP_HOST", _DEFAULT_HTTP_HOST),
        help="Host to bind for streamable HTTP mode. Defaults to DOCBASE_MCP_HOST or 127.0.0.1.",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=_get_default_port(effective_environ),
        help="Port to bind for streamable HTTP mode. Defaults to DOCBASE_MCP_PORT or 8000.",
    )
    parser.add_argument(
        "--allowed-host",
        action="append",
        default=None,
        help=(
            "Allowed Host header value(s) for streamable HTTP mode. "
            "May be repeated or contain comma-separated entries. "
            "Defaults to DOCBASE_MCP_ALLOWED_HOSTS."
        ),
    )
    parser.add_argument(
        "--allowed-origin",
        action="append",
        default=None,
        help=(
            "Allowed Origin header value(s) for streamable HTTP mode. "
            "May be repeated or contain comma-separated entries. "
            "Defaults to DOCBASE_MCP_ALLOWED_ORIGINS."
        ),
    )
    parser.add_argument(
        "--disable-dns-rebinding-protection",
        action="store_true",
        default=_get_env_flag(effective_environ, "DOCBASE_MCP_DISABLE_DNS_REBINDING_PROTECTION"),
        help=(
            "Disable DNS rebinding protection for trusted environments. "
            "Defaults to DOCBASE_MCP_DISABLE_DNS_REBINDING_PROTECTION."
        ),
    )
    parsed = parser.parse_args(list(argv) if argv is not None else None)
    return RuntimeOptions(
        transport=parsed.transport,
        host=parsed.host,
        port=parsed.port,
        allowed_hosts=_merge_list_values(
            parsed.allowed_host,
            _get_env_list(effective_environ, "DOCBASE_MCP_ALLOWED_HOSTS"),
        ),
        allowed_origins=_merge_list_values(
            parsed.allowed_origin,
            _get_env_list(effective_environ, "DOCBASE_MCP_ALLOWED_ORIGINS"),
        ),
        disable_dns_rebinding_protection=parsed.disable_dns_rebinding_protection,
    )


def configure_runtime(server: Any, options: RuntimeOptions) -> None:
    server.settings.host = options.host
    server.settings.port = options.port
    server.settings.transport_security = _build_transport_security(options)


def _read_only_annotations(title: str) -> dict[str, bool | str]:
    return {
        "title": title,
        "readOnlyHint": True,
        "destructiveHint": False,
        "idempotentHint": True,
        "openWorldHint": True,
    }


def _write_annotations(title: str, *, destructive: bool = False) -> dict[str, bool | str]:
    return {
        "title": title,
        "readOnlyHint": False,
        "destructiveHint": destructive,
        "idempotentHint": False,
        "openWorldHint": True,
    }


def _get_header_value(headers: Mapping[str, str], header_name: str) -> str | None:
    for candidate in (header_name, header_name.lower()):
        value = headers.get(candidate)
        if value and value.strip():
            return value.strip()
    return None


def _get_docbase_env_overrides(ctx: Context | None) -> dict[str, str] | None:
    if ctx is None:
        return None

    try:
        # FastMCP intentionally raises ValueError when request context is accessed
        # outside an active request. We treat that as the expected stdio/non-HTTP
        # case and simply fall back to process environment variables.
        request_context = ctx.request_context
    except ValueError:
        return None

    request = request_context.request
    headers = getattr(request, "headers", None)
    if headers is None:
        return None

    for header_name in _DOCBASE_TOKEN_HEADER_NAMES:
        if token := _get_header_value(headers, header_name):
            return {"DOCBASE_TOKEN": token}

    return None


async def _run_command(command: Sequence[str], ctx: Context | None = None) -> DocBaseCommandResult:
    return await runner.run_json(command, env_overrides=_get_docbase_env_overrides(ctx))


async def _run_output_command(
    command: Sequence[str],
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    return await runner.run_output(
        command,
        env_overrides=_get_docbase_env_overrides(ctx),
    )


def _guess_mime_type(file_name: str) -> str | None:
    mime_type, _ = mimetypes.guess_type(file_name)
    return mime_type


def _get_download_file_name(attachment_id: str) -> str:
    file_name = Path(attachment_id).name.strip()
    if file_name in {"", ".", ".."}:
        return "attachment"
    return file_name


def _attachment_uri(attachment_id: str) -> str:
    return f"docbase://attachments/{quote(attachment_id, safe='')}"


def _is_image_mime_type(mime_type: str | None) -> bool:
    return mime_type is not None and mime_type.startswith("image/")


def _build_download_attachment_result(
    command: list[str],
    params: DownloadAttachmentInput,
    output_path: Path,
) -> CallToolResult:
    content = output_path.read_bytes()
    encoded_content = base64.b64encode(content).decode("ascii")
    mime_type = _guess_mime_type(output_path.name) or "application/octet-stream"
    metadata = DownloadedAttachmentMetadata(
        attachment_id=params.attachment_id,
        file_name=output_path.name,
        mime_type=mime_type,
        size_bytes=len(content),
    ).model_dump(mode="json")

    if _is_image_mime_type(mime_type):
        response_content = [
            ImageContent(
                type="image",
                data=encoded_content,
                mimeType=mime_type,
            )
        ]
    else:
        response_content = [
            EmbeddedResource(
                type="resource",
                resource=BlobResourceContents(
                    uri=_attachment_uri(params.attachment_id),
                    mimeType=mime_type,
                    blob=encoded_content,
                ),
            )
        ]

    return CallToolResult(
        content=response_content,
        structuredContent={
            "command": command,
            "attachment": metadata,
        },
    )


@mcp.tool(
    name="docbase_search_posts",
    annotations=_read_only_annotations("Search DocBase posts"),
)
async def docbase_search_posts(
    params: SearchPostsInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Search DocBase posts with the official DocBase CLI query syntax."""
    return await _run_command(build_search_posts_command(params), ctx)


@mcp.tool(
    name="docbase_get_post",
    annotations=_read_only_annotations("Get a DocBase post"),
)
async def docbase_get_post(
    params: GetPostInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Fetch a single DocBase post by numeric post ID."""
    return await _run_command(build_get_post_command(params), ctx)


@mcp.tool(
    name="docbase_create_post",
    annotations=_write_annotations("Create a DocBase post"),
)
async def docbase_create_post(
    params: CreatePostInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Create a DocBase post."""
    return await _run_command(build_create_post_command(params), ctx)


@mcp.tool(
    name="docbase_update_post",
    annotations=_write_annotations("Update a DocBase post"),
)
async def docbase_update_post(
    params: UpdatePostInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Update a DocBase post."""
    return await _run_command(build_update_post_command(params), ctx)


@mcp.tool(
    name="docbase_delete_post",
    annotations=_write_annotations("Delete a DocBase post", destructive=True),
)
async def docbase_delete_post(
    params: GetPostInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Delete a DocBase post."""
    return await _run_output_command(build_delete_post_command(params), ctx)


@mcp.tool(
    name="docbase_archive_post",
    annotations=_write_annotations("Archive a DocBase post"),
)
async def docbase_archive_post(
    params: GetPostInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Archive a DocBase post."""
    return await _run_output_command(build_archive_post_command(params), ctx)


@mcp.tool(
    name="docbase_unarchive_post",
    annotations=_write_annotations("Unarchive a DocBase post"),
)
async def docbase_unarchive_post(
    params: GetPostInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Unarchive a DocBase post."""
    return await _run_output_command(build_unarchive_post_command(params), ctx)


@mcp.tool(
    name="docbase_list_comments",
    annotations=_read_only_annotations("List post comments"),
)
async def docbase_list_comments(
    params: ListCommentsInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """List comments for a DocBase post."""
    return await _run_command(build_list_comments_command(params), ctx)


@mcp.tool(
    name="docbase_create_comment",
    annotations=_write_annotations("Create a DocBase comment"),
)
async def docbase_create_comment(
    params: CreateCommentInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Create a comment for a DocBase post."""
    return await _run_command(build_create_comment_command(params), ctx)


@mcp.tool(
    name="docbase_delete_comment",
    annotations=_write_annotations("Delete a DocBase comment", destructive=True),
)
async def docbase_delete_comment(
    params: DeleteCommentInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Delete a DocBase comment."""
    return await _run_output_command(build_delete_comment_command(params), ctx)


@mcp.tool(
    name="docbase_search_users",
    annotations=_read_only_annotations("Search DocBase users"),
)
async def docbase_search_users(
    params: SearchUsersInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Search DocBase users by partial user name or user ID."""
    return await _run_command(build_search_users_command(params), ctx)


@mcp.tool(
    name="docbase_get_current_user_profile",
    annotations=_read_only_annotations("Get current user profile"),
)
async def docbase_get_current_user_profile(ctx: Context | None = None) -> DocBaseCommandResult:
    """Get the authenticated user's DocBase profile."""
    return await _run_command(build_get_current_user_profile_command(), ctx)


@mcp.tool(
    name="docbase_delete_user",
    annotations=_write_annotations("Delete a DocBase user", destructive=True),
)
async def docbase_delete_user(
    params: DeleteUserInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Remove a user from the current DocBase team."""
    return await _run_output_command(build_delete_user_command(params), ctx)


@mcp.tool(
    name="docbase_get_user_groups",
    annotations=_read_only_annotations("Get user groups"),
)
async def docbase_get_user_groups(
    params: GetUserGroupsInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Get the groups for a DocBase user. This requires owner or admin permissions."""
    return await _run_command(build_get_user_groups_command(params), ctx)


@mcp.tool(
    name="docbase_search_groups",
    annotations=_read_only_annotations("Search DocBase groups"),
)
async def docbase_search_groups(
    params: SearchGroupsInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Search DocBase groups by exact group name or list groups with pagination."""
    return await _run_command(build_search_groups_command(params), ctx)


@mcp.tool(
    name="docbase_get_group",
    annotations=_read_only_annotations("Get a DocBase group"),
)
async def docbase_get_group(
    params: GetGroupInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Fetch a DocBase group by numeric group ID."""
    return await _run_command(build_get_group_command(params), ctx)


@mcp.tool(
    name="docbase_create_group",
    annotations=_write_annotations("Create a DocBase group"),
)
async def docbase_create_group(
    params: CreateGroupInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Create a DocBase group."""
    return await _run_command(build_create_group_command(params), ctx)


@mcp.tool(
    name="docbase_add_group_users",
    annotations=_write_annotations("Add users to a DocBase group"),
)
async def docbase_add_group_users(
    params: ModifyGroupUsersInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Add users to a DocBase group."""
    return await _run_command(build_add_group_users_command(params), ctx)


@mcp.tool(
    name="docbase_remove_group_users",
    annotations=_write_annotations("Remove users from a DocBase group", destructive=True),
)
async def docbase_remove_group_users(
    params: ModifyGroupUsersInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Remove users from a DocBase group."""
    return await _run_command(build_remove_group_users_command(params), ctx)


@mcp.tool(
    name="docbase_list_tags",
    annotations=_read_only_annotations("List DocBase tags"),
)
async def docbase_list_tags(ctx: Context | None = None) -> DocBaseCommandResult:
    """List tags available in the current DocBase team."""
    return await _run_command(build_list_tags_command(), ctx)


@mcp.tool(
    name="docbase_upload_attachment",
    annotations=_write_annotations("Upload a DocBase attachment"),
)
async def docbase_upload_attachment(
    params: UploadAttachmentInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Upload inline attachment contents to DocBase."""
    with TemporaryDirectory(prefix="docbase-mcp-upload-") as temp_dir:
        file_path = Path(temp_dir) / params.file_name
        file_path.write_bytes(params.content)
        return await _run_command(build_upload_attachment_command(str(file_path)), ctx)


@mcp.tool(
    name="docbase_download_attachment",
    annotations=_write_annotations("Download a DocBase attachment"),
)
async def docbase_download_attachment(
    params: DownloadAttachmentInput,
    ctx: Context | None = None,
) -> CallToolResult:
    """Download a DocBase attachment and return its contents."""
    with TemporaryDirectory(prefix="docbase-mcp-download-") as temp_dir:
        output_path = Path(temp_dir) / _get_download_file_name(params.attachment_id)
        result = await _run_output_command(build_download_attachment_command(params, str(output_path)), ctx)
        return _build_download_attachment_result(result.command, params, output_path)


@mcp.tool(
    name="docbase_list_good_jobs",
    annotations=_read_only_annotations("List DocBase good-jobs"),
)
async def docbase_list_good_jobs(
    params: ListGoodJobsInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """List good-jobs for a DocBase post."""
    return await _run_command(build_list_good_jobs_command(params), ctx)


@mcp.tool(
    name="docbase_create_good_job",
    annotations=_write_annotations("Create a DocBase good-job"),
)
async def docbase_create_good_job(
    params: CreateGoodJobInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Create a good-job for a DocBase post."""
    return await _run_command(build_create_good_job_command(params), ctx)


@mcp.tool(
    name="docbase_delete_good_job",
    annotations=_write_annotations("Delete a DocBase good-job", destructive=True),
)
async def docbase_delete_good_job(
    params: DeleteGoodJobInput,
    ctx: Context | None = None,
) -> DocBaseCommandResult:
    """Delete a good-job from a DocBase post."""
    return await _run_output_command(build_delete_good_job_command(params), ctx)


def main(argv: Sequence[str] | None = None) -> None:
    options = parse_runtime_options(argv)
    configure_runtime(mcp, options)
    mcp.run(transport=options.transport)
