from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import docbase_mcp.commands as commands
import docbase_mcp.server as server


@dataclass(frozen=True)
class SupportedCommand:
    cli_command: str
    builder_name: str
    tool_name: str


SUPPORTED_NON_AUTH_COMMANDS: tuple[SupportedCommand, ...] = (
    SupportedCommand("docbase posts search", "build_search_posts_command", "docbase_search_posts"),
    SupportedCommand("docbase posts get", "build_get_post_command", "docbase_get_post"),
    SupportedCommand("docbase posts create", "build_create_post_command", "docbase_create_post"),
    SupportedCommand("docbase posts update", "build_update_post_command", "docbase_update_post"),
    SupportedCommand("docbase posts delete", "build_delete_post_command", "docbase_delete_post"),
    SupportedCommand("docbase posts archive", "build_archive_post_command", "docbase_archive_post"),
    SupportedCommand("docbase posts unarchive", "build_unarchive_post_command", "docbase_unarchive_post"),
    SupportedCommand("docbase comments list", "build_list_comments_command", "docbase_list_comments"),
    SupportedCommand(
        "docbase comments create", "build_create_comment_command", "docbase_create_comment"
    ),
    SupportedCommand(
        "docbase comments delete", "build_delete_comment_command", "docbase_delete_comment"
    ),
    SupportedCommand("docbase users search", "build_search_users_command", "docbase_search_users"),
    SupportedCommand(
        "docbase users get-profile",
        "build_get_current_user_profile_command",
        "docbase_get_current_user_profile",
    ),
    SupportedCommand(
        "docbase users get-groups",
        "build_get_user_groups_command",
        "docbase_get_user_groups",
    ),
    SupportedCommand("docbase users delete", "build_delete_user_command", "docbase_delete_user"),
    SupportedCommand("docbase groups search", "build_search_groups_command", "docbase_search_groups"),
    SupportedCommand("docbase groups get", "build_get_group_command", "docbase_get_group"),
    SupportedCommand("docbase groups create", "build_create_group_command", "docbase_create_group"),
    SupportedCommand(
        "docbase groups add-users", "build_add_group_users_command", "docbase_add_group_users"
    ),
    SupportedCommand(
        "docbase groups remove-users",
        "build_remove_group_users_command",
        "docbase_remove_group_users",
    ),
    SupportedCommand("docbase tags list", "build_list_tags_command", "docbase_list_tags"),
    SupportedCommand(
        "docbase attachments upload",
        "build_upload_attachment_command",
        "docbase_upload_attachment",
    ),
    SupportedCommand(
        "docbase attachments download",
        "build_download_attachment_command",
        "docbase_download_attachment",
    ),
    SupportedCommand(
        "docbase good-jobs list", "build_list_good_jobs_command", "docbase_list_good_jobs"
    ),
    SupportedCommand(
        "docbase good-jobs create", "build_create_good_job_command", "docbase_create_good_job"
    ),
    SupportedCommand(
        "docbase good-jobs delete", "build_delete_good_job_command", "docbase_delete_good_job"
    ),
)

SUPPORTED_POSTS_COMMANDS_FROM_ALLOWED_HELP: tuple[SupportedCommand, ...] = tuple(
    command
    for command in SUPPORTED_NON_AUTH_COMMANDS
    if command.cli_command.startswith("docbase posts ")
)
SUPPORTED_COMMENTS_COMMANDS_FROM_ALLOWED_HELP: tuple[SupportedCommand, ...] = tuple(
    command
    for command in SUPPORTED_NON_AUTH_COMMANDS
    if command.cli_command in {
        "docbase comments list",
        "docbase comments create",
        "docbase comments delete",
    }
)

EXPECTED_BUILDER_NAMES = {command.builder_name for command in SUPPORTED_NON_AUTH_COMMANDS}
EXPECTED_TOOL_NAMES = {command.tool_name for command in SUPPORTED_NON_AUTH_COMMANDS}
EXPECTED_POSTS_BUILDER_NAMES = {
    command.builder_name for command in SUPPORTED_POSTS_COMMANDS_FROM_ALLOWED_HELP
}
EXPECTED_POSTS_TOOL_NAMES = {
    command.tool_name for command in SUPPORTED_POSTS_COMMANDS_FROM_ALLOWED_HELP
}
EXPECTED_COMMENTS_BUILDER_NAMES = {
    command.builder_name for command in SUPPORTED_COMMENTS_COMMANDS_FROM_ALLOWED_HELP
}
EXPECTED_COMMENTS_TOOL_NAMES = {
    command.tool_name for command in SUPPORTED_COMMENTS_COMMANDS_FROM_ALLOWED_HELP
}
README_PATH = Path(__file__).resolve().parents[1] / "README.md"
README_TOOL_SECTION_HEADING = "## 提供している MCP ツール"


def _read_readme() -> str:
    return README_PATH.read_text(encoding="utf-8")


def _read_readme_tool_section() -> str:
    readme = _read_readme()
    section_start = readme.find(README_TOOL_SECTION_HEADING)
    assert section_start != -1, f"{README_TOOL_SECTION_HEADING!r} section not found in README.md"
    section_start += len(README_TOOL_SECTION_HEADING)
    next_heading = readme.find("\n## ", section_start)
    return readme[section_start:] if next_heading == -1 else readme[section_start:next_heading]


def _read_readme_posts_row() -> str:
    match = re.search(r"^\| 投稿 \| (?P<tools>.+?) \|$", _read_readme_tool_section(), re.MULTILINE)
    assert match is not None, "投稿 row not found in README MCP tool section"
    return match.group("tools")


def _read_readme_comments_row() -> str:
    match = re.search(r"^\| コメント \| (?P<tools>.+?) \|$", _read_readme_tool_section(), re.MULTILINE)
    assert match is not None, "コメント row not found in README MCP tool section"
    return match.group("tools")


def test_supported_non_auth_commands_have_builders() -> None:
    actual_builder_names = {
        name
        for name, value in vars(commands).items()
        if name.startswith("build_") and name.endswith("_command") and callable(value)
    }

    assert actual_builder_names == EXPECTED_BUILDER_NAMES


def test_supported_non_auth_commands_are_registered_as_mcp_tools() -> None:
    actual_tool_names = set(server.mcp._tool_manager._tools)

    assert actual_tool_names == EXPECTED_TOOL_NAMES


def test_readme_lists_all_supported_mcp_tools() -> None:
    documented_tool_names = set(re.findall(r"`(docbase_[a-z0-9_]+)`", _read_readme_tool_section()))

    assert documented_tool_names == EXPECTED_TOOL_NAMES


def test_readme_documents_auth_commands_as_out_of_scope() -> None:
    readme = _read_readme()

    assert "`docbase auth login` はサポートしていません" in readme
    assert "認証方式はアクセストークンのみです" in readme


def test_allowed_posts_help_commands_have_builders() -> None:
    actual_builder_names = {
        name
        for name, value in vars(commands).items()
        if name.startswith("build_") and name.endswith("_command") and callable(value)
    }

    assert EXPECTED_POSTS_BUILDER_NAMES <= actual_builder_names


def test_allowed_posts_help_commands_are_registered_as_mcp_tools() -> None:
    actual_tool_names = set(server.mcp._tool_manager._tools)

    assert EXPECTED_POSTS_TOOL_NAMES <= actual_tool_names


def test_readme_lists_all_posts_tools_from_allowed_help_commands() -> None:
    documented_posts_tool_names = set(re.findall(r"`(docbase_[a-z0-9_]+)`", _read_readme_posts_row()))

    assert documented_posts_tool_names == EXPECTED_POSTS_TOOL_NAMES


def test_allowed_comments_help_commands_have_builders() -> None:
    actual_builder_names = {
        name
        for name, value in vars(commands).items()
        if name.startswith("build_") and name.endswith("_command") and callable(value)
    }

    assert EXPECTED_COMMENTS_BUILDER_NAMES <= actual_builder_names


def test_allowed_comments_help_commands_are_registered_as_mcp_tools() -> None:
    actual_tool_names = set(server.mcp._tool_manager._tools)

    assert EXPECTED_COMMENTS_TOOL_NAMES <= actual_tool_names


def test_readme_lists_all_comments_tools_from_allowed_help_commands() -> None:
    documented_comments_tool_names = set(
        re.findall(r"`(docbase_[a-z0-9_]+)`", _read_readme_comments_row())
    )

    assert documented_comments_tool_names == EXPECTED_COMMENTS_TOOL_NAMES
