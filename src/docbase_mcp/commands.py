from __future__ import annotations

from .models import (
    CreateCommentInput,
    CreateGoodJobInput,
    CreateGroupInput,
    CreatePostInput,
    DeleteCommentInput,
    DeleteGoodJobInput,
    DeleteUserInput,
    DownloadAttachmentInput,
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


def _add_option(arguments: list[str], flag: str, value: object | None) -> None:
    if value is None:
        return
    arguments.extend([flag, str(value)])


def _add_flag(arguments: list[str], flag: str, enabled: bool) -> None:
    if enabled:
        arguments.append(flag)


def _add_multi_option(arguments: list[str], flag: str, values: list[object] | None) -> None:
    if not values:
        return
    arguments.append(flag)
    arguments.extend(str(value) for value in values)


def build_search_posts_command(params: SearchPostsInput) -> list[str]:
    arguments = ["posts", "search"]
    _add_option(arguments, "--query", params.query)
    _add_option(arguments, "--page", params.page)
    _add_option(arguments, "--per-page", params.per_page)
    _add_flag(arguments, "--summary", params.summary)
    return arguments


def build_get_post_command(params: GetPostInput) -> list[str]:
    return ["posts", "get", str(params.post_id)]


def build_create_post_command(params: CreatePostInput) -> list[str]:
    arguments = ["posts", "create", "--title", params.title]
    if params.body is not None:
        _add_option(arguments, "--body", params.body)
    else:
        _add_option(arguments, "--body-file", params.body_file)
    _add_flag(arguments, "--draft", params.draft)
    _add_multi_option(arguments, "--tags", params.tags)
    _add_option(arguments, "--scope", params.scope.value)
    _add_multi_option(arguments, "--group-ids", params.group_ids)
    if not params.notice:
        arguments.append("--no-notice")
    _add_option(arguments, "--author-id", params.author_id)
    _add_option(arguments, "--published-at", params.published_at)
    return arguments


def build_update_post_command(params: UpdatePostInput) -> list[str]:
    arguments = ["posts", "update", str(params.post_id)]
    _add_option(arguments, "--title", params.title)
    if params.body is not None:
        _add_option(arguments, "--body", params.body)
    elif params.body_file is not None:
        _add_option(arguments, "--body-file", params.body_file)
    if params.draft is True:
        arguments.append("--draft")
    elif params.draft is False:
        arguments.append("--no-draft")
    _add_multi_option(arguments, "--tags", params.tags)
    if params.scope is not None:
        _add_option(arguments, "--scope", params.scope.value)
    _add_multi_option(arguments, "--group-ids", params.group_ids)
    if params.notice is True:
        arguments.append("--notice")
    elif params.notice is False:
        arguments.append("--no-notice")
    _add_option(arguments, "--author-id", params.author_id)
    _add_option(arguments, "--published-at", params.published_at)
    return arguments


def build_delete_post_command(params: GetPostInput) -> list[str]:
    return ["posts", "delete", str(params.post_id)]


def build_archive_post_command(params: GetPostInput) -> list[str]:
    return ["posts", "archive", str(params.post_id)]


def build_unarchive_post_command(params: GetPostInput) -> list[str]:
    return ["posts", "unarchive", str(params.post_id)]


def build_list_comments_command(params: ListCommentsInput) -> list[str]:
    arguments = ["comments", "list", str(params.post_id)]
    _add_option(arguments, "--page", params.page)
    _add_option(arguments, "--per-page", params.per_page)
    _add_option(arguments, "--order", params.order.value)
    _add_option(arguments, "--created-after", params.created_after)
    _add_option(arguments, "--created-before", params.created_before)
    return arguments


def build_create_comment_command(params: CreateCommentInput) -> list[str]:
    arguments = ["comments", "create", str(params.post_id)]
    if params.body is not None:
        _add_option(arguments, "--body", params.body)
    else:
        _add_option(arguments, "--body-file", params.body_file)
    if not params.notice:
        arguments.append("--no-notice")
    _add_option(arguments, "--author-id", params.author_id)
    _add_option(arguments, "--published-at", params.published_at)
    return arguments


def build_delete_comment_command(params: DeleteCommentInput) -> list[str]:
    return ["comments", "delete", str(params.comment_id)]


def build_search_users_command(params: SearchUsersInput) -> list[str]:
    arguments = ["users", "search"]
    _add_option(arguments, "--query", params.query)
    _add_option(arguments, "--page", params.page)
    _add_option(arguments, "--per-page", params.per_page)
    return arguments


def build_get_current_user_profile_command() -> list[str]:
    return ["users", "get-profile"]


def build_get_user_groups_command(params: GetUserGroupsInput) -> list[str]:
    arguments = ["users", "get-groups", str(params.user_id)]
    _add_option(arguments, "--page", params.page)
    _add_option(arguments, "--per-page", params.per_page)
    return arguments


def build_delete_user_command(params: DeleteUserInput) -> list[str]:
    return ["users", "delete", str(params.user_id)]


def build_search_groups_command(params: SearchGroupsInput) -> list[str]:
    arguments = ["groups", "search"]
    _add_option(arguments, "--name", params.name)
    _add_option(arguments, "--page", params.page)
    _add_option(arguments, "--per-page", params.per_page)
    return arguments


def build_get_group_command(params: GetGroupInput) -> list[str]:
    return ["groups", "get", str(params.group_id)]


def build_create_group_command(params: CreateGroupInput) -> list[str]:
    arguments = ["groups", "create", "--name", params.name]
    _add_option(arguments, "--description", params.description)
    return arguments


def build_add_group_users_command(params: ModifyGroupUsersInput) -> list[str]:
    arguments = ["groups", "add-users", str(params.group_id)]
    _add_multi_option(arguments, "--user-ids", params.user_ids)
    return arguments


def build_remove_group_users_command(params: ModifyGroupUsersInput) -> list[str]:
    arguments = ["groups", "remove-users", str(params.group_id)]
    _add_multi_option(arguments, "--user-ids", params.user_ids)
    return arguments


def build_list_tags_command() -> list[str]:
    return ["tags", "list"]


def build_upload_attachment_command(params: UploadAttachmentInput) -> list[str]:
    return ["attachments", "upload", "--file", params.file_path]


def build_download_attachment_command(params: DownloadAttachmentInput) -> list[str]:
    return ["attachments", "download", params.attachment_id, "--output", params.output_path]


def build_list_good_jobs_command(params: ListGoodJobsInput) -> list[str]:
    arguments = ["good-jobs", "list", str(params.post_id)]
    _add_option(arguments, "--page", params.page)
    _add_option(arguments, "--per-page", params.per_page)
    _add_option(arguments, "--order", params.order.value)
    _add_option(arguments, "--created-after", params.created_after)
    _add_option(arguments, "--created-before", params.created_before)
    return arguments


def build_create_good_job_command(params: CreateGoodJobInput) -> list[str]:
    arguments = ["good-jobs", "create", str(params.post_id)]
    if not params.notice:
        arguments.append("--no-notice")
    _add_option(arguments, "--author-id", params.author_id)
    _add_option(arguments, "--published-at", params.published_at)
    return arguments


def build_delete_good_job_command(params: DeleteGoodJobInput) -> list[str]:
    return ["good-jobs", "delete", str(params.post_id), str(params.good_job_id)]


def build_auth_logout_command() -> list[str]:
    return ["auth", "logout"]


def build_auth_status_command() -> list[str]:
    return ["auth", "status"]
