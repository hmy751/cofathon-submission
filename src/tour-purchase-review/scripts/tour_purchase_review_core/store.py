"""Atomic JSON persistence with an optimistic-revision transaction boundary."""

from __future__ import annotations

import json
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Iterator

import fcntl

from .contract import ContractError, ReviewError, validate_state


class StoreError(ReviewError):
    def __init__(self, code: str, message: str):
        super().__init__(code, message)


def load_json_file(path_value: str | os.PathLike[str]) -> Any:
    path = Path(path_value)
    try:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)
    except FileNotFoundError as error:
        raise StoreError("FILE_NOT_FOUND", f"file not found: {path}") from error
    except json.JSONDecodeError as error:
        raise StoreError("INVALID_JSON", f"invalid JSON in {path}: {error.msg}") from error
    except OSError as error:
        raise StoreError("READ_ERROR", f"cannot read {path}: {error}") from error


def load_state(path_value: str | os.PathLike[str]) -> dict[str, Any]:
    value = load_json_file(path_value)
    if not isinstance(value, dict):
        raise ContractError("state must be an object", "$state")
    return validate_state(value)


@contextmanager
def _exclusive_lock(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = path.with_name(f".{path.name}.lock")
    try:
        with lock_path.open("a+", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError as error:
        raise StoreError("LOCK_ERROR", f"cannot lock state {path}: {error}") from error


def _atomic_write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            temporary_path = handle.name
            json.dump(value, handle, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary_path, path)
        temporary_path = None
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    except (OSError, TypeError, ValueError) as error:
        if temporary_path is not None:
            try:
                os.unlink(temporary_path)
            except OSError:
                pass
        raise StoreError("WRITE_ERROR", f"cannot atomically write {path}: {error}") from error


def create_state(path_value: str | os.PathLike[str], state: dict[str, Any]) -> dict[str, Any]:
    path = Path(path_value)
    with _exclusive_lock(path):
        if path.exists():
            raise StoreError("STATE_ALREADY_EXISTS", f"state already exists: {path}")
        validated = validate_state(state)
        _atomic_write(path, validated)
    return validated


def update_state(
    path_value: str | os.PathLike[str],
    operation: Callable[[dict[str, Any]], tuple[dict[str, Any], bool]],
) -> dict[str, Any]:
    path = Path(path_value)
    with _exclusive_lock(path):
        current = load_state(path)
        updated, changed = operation(current)
        validated = validate_state(updated)
        if changed:
            _atomic_write(path, validated)
        elif validated != current:
            raise StoreError(
                "INVALID_NOOP",
                "operation reported no change but returned a different state",
            )
        return validated
