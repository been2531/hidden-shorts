"""Shared YouTube upload library for Hidden Systems and GlobeFlip.

No channel secrets live here. Pass token/client-secret paths (or YTUPLOAD_TOKEN /
YTUPLOAD_CLIENT_SECRET) and an expected_channel_id; authenticate() refuses any
other channel before a write. See README.md for GlobeFlip migration notes.
"""
from .core import (
    API,
    UPLOAD_API,
    KST,
    CHUNK,
    SCOPE_FORCE_SSL,
    VALID_CATEGORIES,
    TOKEN_ENV,
    CLIENT_ENV,
    Fail,
    QuotaExceeded,
    http,
    is_quota_error,
    resolve_credential_paths,
    require_expected_channel_id,
    notify_channel_mismatch,
    refresh_access_token,
    list_my_channels,
    check_channel,
    parse_publish_at,
    build_video_body,
    resumable_insert,
    upload_captions,
    add_to_playlist,
    update_video_status,
    get_video,
    post_comment,
    PIN_NOT_IN_API,
    set_thumbnail,
    Client,
)

__all__ = [
    "API", "UPLOAD_API", "KST", "CHUNK", "SCOPE_FORCE_SSL", "VALID_CATEGORIES",
    "TOKEN_ENV", "CLIENT_ENV", "Fail", "QuotaExceeded", "http", "is_quota_error",
    "resolve_credential_paths", "require_expected_channel_id", "notify_channel_mismatch",
    "refresh_access_token", "list_my_channels",
    "check_channel", "parse_publish_at", "build_video_body", "resumable_insert",
    "upload_captions", "add_to_playlist", "update_video_status", "get_video", "post_comment", "PIN_NOT_IN_API",
    "set_thumbnail", "Client",
]
