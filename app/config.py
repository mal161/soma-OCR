"""Settings, read once from environment variables."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from app.inputs import language_codes


def _parse_keys(raw: str) -> dict[str, str]:
    keys: dict[str, str] = {}
    for pair in (p.strip() for p in raw.split(",")):
        if not pair:
            continue
        name, sep, key = pair.partition(":")
        name, key = name.strip(), key.strip()
        if not sep or not name or not key:
            raise ValueError("API_KEYS must be comma-separated name:key pairs, e.g. client-a:secret1,client-b:secret2")
        keys[name] = key
    return keys


def _positive_int(env: Mapping[str, str], name: str, default: int) -> int:
    value = int(env.get(name) or default)
    if value <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return value


def _languages(env: Mapping[str, str]) -> str:
    value = (env.get("DEFAULT_LANGUAGES") or "eng").strip()
    if language_codes(value) is None:
        raise ValueError(f"DEFAULT_LANGUAGES={value!r} must be Tesseract language codes joined by '+', e.g. eng+swa")
    return value


@dataclass(frozen=True)
class Settings:
    api_keys: dict[str, str] = field(default_factory=dict)  # client name -> key
    max_file_bytes: int = 10 * 1024 * 1024
    max_pages: int = 20
    default_languages: str = "eng"
    cors_origins: list[str] = field(default_factory=list)
    max_concurrent: int = 2

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> Settings:
        return cls(
            api_keys=_parse_keys(env.get("API_KEYS", "")),
            max_file_bytes=_positive_int(env, "MAX_FILE_MB", 10) * 1024 * 1024,
            max_pages=_positive_int(env, "MAX_PAGES", 20),
            default_languages=_languages(env),
            cors_origins=[o.strip() for o in env.get("CORS_ORIGINS", "").split(",") if o.strip()],
            max_concurrent=_positive_int(env, "MAX_CONCURRENT", 2),
        )
