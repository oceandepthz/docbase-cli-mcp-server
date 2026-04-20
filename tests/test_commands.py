from docbase_mcp.commands import (
    build_add_group_users_command,
    build_create_post_command,
    build_download_attachment_command,
    build_list_comments_command,
    build_list_good_jobs_command,
    build_search_posts_command,
    build_upload_attachment_command,
    build_update_post_command,
)
from docbase_mcp.models import (
    DownloadAttachmentInput,
    ListCommentsInput,
    ListGoodJobsInput,
    ModifyGroupUsersInput,
    PostScope,
    SearchPostsInput,
    SortOrder,
    CreatePostInput,
    UpdatePostInput,
)


def test_build_search_posts_command_omits_query_when_not_set() -> None:
    params = SearchPostsInput(page=2, per_page=25, summary=True)

    assert build_search_posts_command(params) == [
        "posts",
        "search",
        "--page",
        "2",
        "--per-page",
        "25",
        "--summary",
    ]


def test_build_list_comments_command_includes_filters() -> None:
    params = ListCommentsInput(
        post_id=42,
        page=3,
        per_page=50,
        order=SortOrder.DESC,
        created_after="2026-01-01",
        created_before="2026-02-01",
    )

    assert build_list_comments_command(params) == [
        "comments",
        "list",
        "42",
        "--page",
        "3",
        "--per-page",
        "50",
        "--order",
        "desc",
        "--created-after",
        "2026-01-01",
        "--created-before",
        "2026-02-01",
    ]


def test_build_list_good_jobs_command_uses_docbase_order_values() -> None:
    params = ListGoodJobsInput(post_id=7, order=SortOrder.ASC)

    assert build_list_good_jobs_command(params) == [
        "good-jobs",
        "list",
        "7",
        "--page",
        "1",
        "--per-page",
        "100",
        "--order",
        "asc",
    ]


def test_build_create_post_command_includes_mutating_options() -> None:
    params = CreatePostInput(
        title="New post",
        body="Hello",
        draft=True,
        tags=["tag-1", "tag-2"],
        scope=PostScope.GROUP,
        group_ids=[10, 20],
        notice=False,
        author_id=3,
        published_at="2026-01-01T00:00:00+09:00",
    )

    assert build_create_post_command(params) == [
        "posts",
        "create",
        "--title",
        "New post",
        "--body",
        "Hello",
        "--draft",
        "--tags",
        "tag-1",
        "tag-2",
        "--scope",
        "group",
        "--group-ids",
        "10",
        "20",
        "--no-notice",
        "--author-id",
        "3",
        "--published-at",
        "2026-01-01T00:00:00+09:00",
    ]


def test_build_update_post_command_uses_tri_state_flags() -> None:
    params = UpdatePostInput(
        post_id=55,
        body_file="/tmp/body.md",
        draft=False,
        notice=True,
    )

    assert build_update_post_command(params) == [
        "posts",
        "update",
        "55",
        "--body-file",
        "/tmp/body.md",
        "--no-draft",
        "--notice",
    ]


def test_build_add_group_users_command_expands_user_ids() -> None:
    params = ModifyGroupUsersInput(group_id=8, user_ids=[1, 2, 3])

    assert build_add_group_users_command(params) == [
        "groups",
        "add-users",
        "8",
        "--user-ids",
        "1",
        "2",
        "3",
    ]


def test_build_upload_attachment_command_uses_materialized_file_path() -> None:
    assert build_upload_attachment_command(r"C:\temp\hello.txt") == [
        "attachments",
        "upload",
        "--file",
        r"C:\temp\hello.txt",
    ]


def test_build_download_attachment_command_uses_output_path() -> None:
    params = DownloadAttachmentInput(attachment_id="abc123.txt")

    assert build_download_attachment_command(params, r"C:\temp\output.txt") == [
        "attachments",
        "download",
        "abc123.txt",
        "--output",
        r"C:\temp\output.txt",
    ]
