"""通用 ``.env`` 文件读写：定位、按键解析、值校验、带备份的原子写入。

只改目标键：已存在的键原地替换（重复键替换最后一次，与 dotenv “后者生效”一致），
不存在的键追加到调用方给定的注释块下；其他行、注释、顺序和换行风格原样保留。
写入前先生成带时间戳的备份（不覆盖旧备份），再写同目录临时文件、``fsync``、
``os.replace``，失败时原文件不变。本模块不导入任何框架。
"""

from __future__ import annotations

import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Mapping

ENV_VALUE_MAX_LENGTH = 2048
FILE_MODE = 0o600

_KEY = re.compile(r"^[A-Z][A-Z0-9_]*$")
_ASSIGNMENT = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=(.*)$")
_FORBIDDEN_CHARACTERS = {'"': "双引号", "\\": "反斜杠", "$": "$", "`": "反引号"}


class EnvFileError(Exception):
    """``.env`` 读写失败；``reason`` 为稳定的原因码，``message`` 为可展示的具体说明。"""

    def __init__(self, reason: str, message: str) -> None:
        super().__init__(message)
        self.reason = reason
        self.message = message


@dataclass(frozen=True)
class EnvValue:
    value: str
    occurrences: int


@dataclass(frozen=True)
class EnvWriteResult:
    path: Path
    backup: Path | None
    replaced: tuple[str, ...]
    appended: tuple[str, ...]
    duplicates: tuple[str, ...]


@dataclass(frozen=True)
class _Assignment:
    key: str
    value: str
    start: int
    end: int


def locate_env_file(configured: Any, cwd: str | Path | None = None) -> Path:
    """定位 NoneBot 实际加载的 env 文件。

    ``configured`` 为 ``driver.config._env_file``：字符串 / 路径直接使用；元组 / 列表
    取最后一个（dotenv 中优先级最高的环境文件，如 ``(".env", ".env.dev")`` 取 ``.env.dev``）；
    都没有时依次找已存在的 ``.env.dev``、``.env``，仍没有则新建 ``.env.dev``。
    """
    base = Path(cwd) if cwd is not None else Path.cwd()
    candidate: Any = configured
    if isinstance(candidate, (list, tuple)):
        candidate = next((item for item in reversed(candidate) if isinstance(item, (str, Path)) and str(item)), None)
    if isinstance(candidate, (str, Path)) and str(candidate):
        path = Path(candidate)
        return path if path.is_absolute() else base / path
    for name in (".env.dev", ".env"):
        path = base / name
        if path.exists():
            return path
    return base / ".env.dev"


def validate_env_key(key: Any) -> str | None:
    text = str(key or "")
    if not _KEY.match(text):
        return f"键名 {text!r} 不合法"
    return None


def validate_env_value(value: Any) -> str | None:
    """值白名单：拒绝换行、回车、引号、反斜杠、``$``、反引号和其他控制字符。"""
    text = "" if value is None else str(value)
    if len(text) > ENV_VALUE_MAX_LENGTH:
        return f"值过长（最多 {ENV_VALUE_MAX_LENGTH} 个字符）"
    if "\n" in text or "\r" in text:
        return "值不能包含换行"
    for character, name in _FORBIDDEN_CHARACTERS.items():
        if character in text:
            return f"值不能包含{name}"
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        return "值不能包含控制字符"
    return None


def _unquote(raw: str) -> str:
    text = raw.strip()
    if text[:1] in {'"', "'"}:
        closing = text.find(text[0], 1)
        return text[1:closing] if closing > 0 else text[1:]
    for marker in (" #", "\t#"):
        index = text.find(marker)
        if index >= 0:
            text = text[:index]
    return text.strip()


def _parse(lines: list[str]) -> list[_Assignment]:
    """逐行解析赋值；引号未在本行闭合的值（如多行 ``QQ_BOTS='...'``）一直读到闭合引号。"""
    assignments: list[_Assignment] = []
    index = 0
    while index < len(lines):
        line = lines[index].rstrip("\r\n")
        match = _ASSIGNMENT.match(line)
        if match is None or line.lstrip().startswith("#"):
            index += 1
            continue
        key, rest = match.group(1), match.group(2)
        stripped = rest.lstrip()
        start = index
        if stripped[:1] in {'"', "'"} and stripped.count(stripped[0]) == 1:
            quote = stripped[0]
            collected = [rest]
            while index + 1 < len(lines):
                index += 1
                following = lines[index].rstrip("\r\n")
                collected.append(following)
                if quote in following:
                    break
            rest = "\n".join(collected)
        assignments.append(_Assignment(key=key, value=_unquote(rest), start=start, end=index))
        index += 1
    return assignments


def _read_bytes(path: Path) -> bytes:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return b""
    except OSError as exc:
        raise EnvFileError("env_read_failed", f"读取 {path} 失败：{exc.strerror or exc}") from exc


def _decode(path: Path, data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise EnvFileError("env_decode_failed", f"{path} 不是 UTF-8 文本，无法安全修改") from exc


def _read_text(path: Path) -> str:
    """按原样读取（不做通用换行转换），保证 ``\\r\\n`` 文件写回后换行风格不变。"""
    return _decode(path, _read_bytes(path))


def read_env_values(path: str | Path, keys: Iterable[str]) -> dict[str, EnvValue | None]:
    """读取指定键：返回最后一次出现的值与出现次数；不存在的键为 ``None``。"""
    wanted = list(keys)
    assignments = _parse(_read_text(Path(path)).splitlines(keepends=True))
    result: dict[str, EnvValue | None] = {}
    for key in wanted:
        matches = [item for item in assignments if item.key == key]
        result[key] = EnvValue(matches[-1].value, len(matches)) if matches else None
    return result


def _format(key: str, value: str) -> str:
    return f'{key}="{value}"'


def _backup(path: Path, data: bytes, now: datetime) -> Path:
    stamp = now.strftime("%Y%m%d%H%M%S")
    for attempt in range(1000):
        suffix = f".bak.{stamp}" if attempt == 0 else f".bak.{stamp}.{attempt}"
        candidate = path.with_name(path.name + suffix)
        try:
            descriptor = os.open(candidate, os.O_WRONLY | os.O_CREAT | os.O_EXCL, FILE_MODE)
        except FileExistsError:
            continue
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
        except BaseException:
            try:
                os.unlink(candidate)
            except OSError:
                pass
            raise
        os.chmod(candidate, FILE_MODE)
        return candidate
    raise EnvFileError("env_backup_failed", f"无法为 {path.name} 生成不重名的备份文件")


def _atomic_write(path: Path, data: bytes) -> None:
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temporary, FILE_MODE)
        os.replace(temporary, path)
    except BaseException:
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    try:
        directory = os.open(path.parent, os.O_RDONLY)
    except OSError:
        return
    try:
        os.fsync(directory)
    except OSError:
        pass
    finally:
        os.close(directory)


def write_env_values(
    path: str | Path,
    updates: Mapping[str, str],
    *,
    allowed_keys: Iterable[str],
    header: str,
    now: datetime | None = None,
) -> EnvWriteResult:
    """把 ``updates`` 写入 env 文件；键必须在白名单内，值须通过 :func:`validate_env_value`。"""
    allowed = set(allowed_keys)
    for key, value in updates.items():
        if key not in allowed:
            raise EnvFileError("env_key_not_allowed", f"不允许写入键 {key}")
        key_error = validate_env_key(key)
        if key_error:
            raise EnvFileError("env_key_invalid", key_error)
        value_error = validate_env_value(value)
        if value_error:
            raise EnvFileError("env_value_invalid", f"{key}：{value_error}")
    if not header.startswith("#") or "\n" in header or "\r" in header:
        raise EnvFileError("env_header_invalid", "注释块标题必须是单行注释")

    target = Path(path)
    if target.is_symlink():
        target = target.resolve()
    existed = target.exists()
    raw = _read_bytes(target)
    original = _decode(target, raw)
    newline = "\r\n" if "\r\n" in original else "\n"
    lines = original.splitlines(keepends=True)
    assignments = _parse(lines)

    replaced: list[str] = []
    duplicates: list[str] = []
    pending: list[str] = []
    for key, value in updates.items():
        matches = [item for item in assignments if item.key == key]
        if not matches:
            pending.append(key)
            continue
        if len(matches) > 1:
            duplicates.append(key)
        last = matches[-1]
        ending = lines[last.end][len(lines[last.end].rstrip("\r\n")):] or newline
        lines[last.start : last.end + 1] = [_format(key, value) + ending] + [""] * (last.end - last.start)
        replaced.append(key)
    lines = [line for line in lines if line != ""]

    if pending:
        if lines and not lines[-1].endswith(("\n", "\r")):
            lines[-1] += newline
        header_index = next((i for i, line in enumerate(lines) if line.rstrip("\r\n") == header), None)
        new_lines = [_format(key, updates[key]) + newline for key in pending]
        if header_index is None:
            if lines and lines[-1].strip():
                lines.append(newline)
            lines.extend([header + newline, *new_lines])
        else:
            lines[header_index + 1 : header_index + 1] = new_lines

    data = "".join(lines).encode("utf-8")
    clock = now or datetime.now()
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        backup = _backup(target, raw, clock) if existed else None
        _atomic_write(target, data)
    except EnvFileError:
        raise
    except OSError as exc:
        raise EnvFileError("env_write_failed", f"写入 {target} 失败：{exc.strerror or exc}") from exc
    return EnvWriteResult(
        path=target,
        backup=backup,
        replaced=tuple(replaced),
        appended=tuple(pending),
        duplicates=tuple(duplicates),
    )


__all__ = [
    "ENV_VALUE_MAX_LENGTH",
    "EnvFileError",
    "EnvValue",
    "EnvWriteResult",
    "locate_env_file",
    "read_env_values",
    "validate_env_key",
    "validate_env_value",
    "write_env_values",
]
