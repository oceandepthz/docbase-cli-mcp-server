from __future__ import annotations

from enum import Enum
from pathlib import PurePosixPath, PureWindowsPath
from typing import Any, Self

from pydantic import Base64Bytes, BaseModel, ConfigDict, Field, field_validator, model_validator


class ToolInputModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        validate_assignment=True,
    )


def _is_bare_file_name(value: str) -> bool:
    if value in {"", ".", ".."}:
        return False

    posix_path = PurePosixPath(value)
    windows_path = PureWindowsPath(value)
    return (
        posix_path.name == value
        and windows_path.name == value
        and windows_path.drive == ""
        and windows_path.root == ""
    )


class SortOrder(str, Enum):
    ASC = "asc"
    DESC = "desc"


class PostScope(str, Enum):
    EVERYONE = "everyone"
    GROUP = "group"
    PRIVATE = "private"


class DocBaseCommandResult(ToolInputModel):
    command: list[str] = Field(
        description=(
            "DocBase CLI arguments that were executed, excluding the executable path "
            "and environment-based authentication values."
        )
    )
    data: Any = Field(
        description="Command result payload, such as parsed JSON, text output, or attachment data."
    )


class SearchPostsInput(ToolInputModel):
    query: str | None = Field(
        default=None,
        description="DocBase search query syntax such as 'group:開発 tag:API'.",
    )
    page: int = Field(default=1, ge=1, description="1-based page number.")
    per_page: int = Field(
        default=10,
        ge=1,
        le=100,
        description="Maximum number of results to return per page (max 100).",
    )
    summary: bool = Field(
        default=False,
        description="Request summarized body text or the first 1000 characters when supported by the CLI.",
    )


class GetPostInput(ToolInputModel):
    post_id: int = Field(description="DocBase post ID.", ge=1)


class ListCommentsInput(ToolInputModel):
    post_id: int = Field(description="DocBase post ID.", ge=1)
    page: int = Field(default=1, ge=1, description="1-based page number.")
    per_page: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of comments to return per page (max 100).",
    )
    order: SortOrder = Field(default=SortOrder.ASC, description="Sort order for returned comments.")
    created_after: str | None = Field(
        default=None,
        description="Only include comments created on or after this date, for example '2026-01-01'.",
    )
    created_before: str | None = Field(
        default=None,
        description="Only include comments created on or before this date, for example '2026-01-01'.",
    )


class SearchUsersInput(ToolInputModel):
    query: str | None = Field(
        default=None,
        description="Partial DocBase user name or user ID to search for.",
    )
    page: int = Field(default=1, ge=1, description="1-based page number.")
    per_page: int = Field(
        default=100,
        ge=1,
        le=100,
        description="Maximum number of users to return per page (max 100).",
    )


class GetUserGroupsInput(ToolInputModel):
    user_id: int = Field(description="Numeric DocBase user ID.", ge=1)
    page: int = Field(default=1, ge=1, description="1-based page number.")
    per_page: int = Field(
        default=20,
        ge=1,
        le=100,
        description="Maximum number of groups to return per page (max 100).",
    )


class SearchGroupsInput(ToolInputModel):
    name: str | None = Field(
        default=None,
        description="Exact DocBase group name to match.",
    )
    page: int = Field(default=1, ge=1, description="1-based page number.")
    per_page: int = Field(
        default=100,
        ge=1,
        le=200,
        description="Maximum number of groups to return per page (max 200).",
    )


class GetGroupInput(ToolInputModel):
    group_id: int = Field(description="Numeric DocBase group ID.", ge=1)


class ListGoodJobsInput(ToolInputModel):
    post_id: int = Field(description="DocBase post ID.", ge=1)
    page: int = Field(default=1, ge=1, description="1-based page number.")
    per_page: int = Field(
        default=100,
        ge=1,
        le=500,
        description="Maximum number of good-jobs to return per page (max 500).",
    )
    order: SortOrder = Field(default=SortOrder.ASC, description="Sort order for returned good-jobs.")
    created_after: str | None = Field(
        default=None,
        description="Only include good-jobs created on or after this date, for example '2026-01-01'.",
    )
    created_before: str | None = Field(
        default=None,
        description="Only include good-jobs created on or before this date, for example '2026-01-01'.",
    )


class CreatePostInput(ToolInputModel):
    title: str = Field(description="Post title.")
    body: str | None = Field(default=None, description="Post body in Markdown.")
    body_file: str | None = Field(
        default=None,
        description="Path to a Markdown file whose contents should be used as the post body.",
    )
    draft: bool = Field(default=False, description="Create the post as a draft.")
    tags: list[str] | None = Field(default=None, min_length=1, description="Tags to assign to the post.")
    scope: PostScope = Field(default=PostScope.PRIVATE, description="Visibility scope for the post.")
    group_ids: list[int] | None = Field(
        default=None,
        min_length=1,
        description="Group IDs to share the post with when using group scope.",
    )
    notice: bool = Field(default=True, description="Whether the create operation should notify watchers.")
    author_id: int | None = Field(default=None, ge=1, description="User ID to attribute as the author.")
    published_at: str | None = Field(
        default=None,
        description="Publish timestamp in ISO-8601 format, for example '2026-01-01T00:00:00+09:00'.",
    )

    @model_validator(mode="after")
    def validate_body_source(self) -> Self:
        if bool(self.body) == bool(self.body_file):
            raise ValueError("Exactly one of `body` or `body_file` must be provided.")
        return self


class UpdatePostInput(ToolInputModel):
    post_id: int = Field(description="DocBase post ID.", ge=1)
    title: str | None = Field(default=None, description="Updated post title.")
    body: str | None = Field(default=None, description="Updated post body in Markdown.")
    body_file: str | None = Field(
        default=None,
        description="Path to a Markdown file whose contents should be used as the updated post body.",
    )
    draft: bool | None = Field(
        default=None,
        description="Set to true for --draft, false for --no-draft, or omit to leave unchanged.",
    )
    tags: list[str] | None = Field(default=None, min_length=1, description="Replacement tags for the post.")
    scope: PostScope | None = Field(default=None, description="Updated visibility scope for the post.")
    group_ids: list[int] | None = Field(
        default=None,
        min_length=1,
        description="Replacement group IDs when updating a group-scoped post.",
    )
    notice: bool | None = Field(
        default=None,
        description="Set to true for --notice, false for --no-notice, or omit to leave unchanged.",
    )
    author_id: int | None = Field(default=None, ge=1, description="User ID to attribute as the author.")
    published_at: str | None = Field(
        default=None,
        description="Publish timestamp in ISO-8601 format, for example '2026-01-01T00:00:00+09:00'.",
    )

    @model_validator(mode="after")
    def validate_body_source(self) -> Self:
        if self.body and self.body_file:
            raise ValueError("Only one of `body` or `body_file` can be provided.")
        return self


class CreateCommentInput(ToolInputModel):
    post_id: int = Field(description="DocBase post ID.", ge=1)
    body: str | None = Field(default=None, description="Comment body in Markdown.")
    body_file: str | None = Field(
        default=None,
        description="Path to a Markdown file whose contents should be used as the comment body.",
    )
    notice: bool = Field(default=True, description="Whether the comment should notify watchers.")
    author_id: int | None = Field(default=None, ge=1, description="User ID to attribute as the author.")
    published_at: str | None = Field(
        default=None,
        description="Publish timestamp in ISO-8601 format, for example '2026-01-01T00:00:00+09:00'.",
    )

    @model_validator(mode="after")
    def validate_body_source(self) -> Self:
        if bool(self.body) == bool(self.body_file):
            raise ValueError("Exactly one of `body` or `body_file` must be provided.")
        return self


class DeleteCommentInput(ToolInputModel):
    comment_id: int = Field(description="DocBase comment ID.", ge=1)


class DeleteUserInput(ToolInputModel):
    user_id: int = Field(description="Numeric DocBase user ID.", ge=1)


class CreateGroupInput(ToolInputModel):
    name: str = Field(description="Group name.")
    description: str | None = Field(default=None, description="Optional group description.")


class ModifyGroupUsersInput(ToolInputModel):
    group_id: int = Field(description="Numeric DocBase group ID.", ge=1)
    user_ids: list[int] = Field(
        min_length=1,
        description="One or more user IDs to add to or remove from the group.",
    )


class AttachmentContent(ToolInputModel):
    file_name: str = Field(min_length=1, description="Attachment file name without directory segments.")
    mime_type: str | None = Field(
        default=None,
        description="Optional MIME type, for example 'image/png'.",
    )
    content: Base64Bytes = Field(description="Base64-encoded attachment contents.")

    @field_validator("file_name")
    @classmethod
    def validate_file_name(cls, value: str) -> str:
        if not _is_bare_file_name(value):
            raise ValueError("`file_name` must be a single file name without directory segments.")
        return value


class UploadAttachmentInput(AttachmentContent):
    pass


class DownloadAttachmentInput(ToolInputModel):
    attachment_id: str = Field(
        min_length=1,
        description="DocBase attachment ID, usually including the file extension.",
    )


class DownloadedAttachmentData(ToolInputModel):
    attachment_id: str = Field(
        min_length=1,
        description="DocBase attachment ID, usually including the file extension.",
    )
    file_name: str = Field(min_length=1, description="Attachment file name without directory segments.")
    mime_type: str | None = Field(
        default=None,
        description="Optional MIME type, for example 'image/png'.",
    )
    content: str = Field(description="Base64-encoded attachment contents.")
    size_bytes: int = Field(ge=0, description="Decoded attachment size in bytes.")

    @field_validator("file_name")
    @classmethod
    def validate_file_name(cls, value: str) -> str:
        if not _is_bare_file_name(value):
            raise ValueError("`file_name` must be a single file name without directory segments.")
        return value


class CreateGoodJobInput(ToolInputModel):
    post_id: int = Field(description="DocBase post ID.", ge=1)
    notice: bool = Field(default=True, description="Whether the good-job should notify watchers.")
    author_id: int | None = Field(default=None, ge=1, description="User ID to attribute as the author.")
    published_at: str | None = Field(
        default=None,
        description="Publish timestamp in ISO-8601 format, for example '2026-01-01T00:00:00+09:00'.",
    )


class DeleteGoodJobInput(ToolInputModel):
    post_id: int = Field(description="DocBase post ID.", ge=1)
    good_job_id: int = Field(description="DocBase good-job ID.", ge=1)
