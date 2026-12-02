"""Shared upload policy: file count and rendered page count are independent caps."""

MAX_UPLOAD_FILES = 10
MAX_UPLOAD_PAGES = 10
MAX_UPLOAD_MB = 10
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
