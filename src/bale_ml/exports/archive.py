"""Bounded JSON/CSV/PNG result archives; no extraction or model deserialization."""

from datetime import date, datetime
import hashlib
import io
import json
import math
from pathlib import Path, PurePosixPath
import stat
import zipfile

import numpy as np
import pandas as pd

MAX_COMPRESSED = 128 * 1024**2
MAX_UNCOMPRESSED = 512 * 1024**2
MAX_ENTRY = 128 * 1024**2


class ExportValidationError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ExportValidationError(message)


def clean_json(value):
    """Represent unavailable numerical values as JSON null, never NaN/Infinity."""
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, dict):
        return {str(k): clean_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, np.ndarray)):
        return [clean_json(v) for v in value]
    if isinstance(value, (date, datetime, pd.Timestamp)):
        return value.isoformat()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(value) else None
    if isinstance(value, np.bool_):
        return bool(value)
    return value


def json_bytes(value):
    return (json.dumps(clean_json(value), sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode("utf-8")


def records(frame, columns=None):
    return clean_json((frame[columns] if columns is not None else frame).to_dict("records"))


def safe_path(name):
    path = PurePosixPath(name)
    return bool(name) and "\\" not in name and ":" not in name and not path.is_absolute() and not name.endswith("/") and all(part not in {"", ".", ".."} for part in name.split("/"))


def read_archive(source, *, allowed, max_files=64, max_total=MAX_UNCOMPRESSED):
    try:
        if not isinstance(source, bytes):
            path = Path(source)
            require(path.stat().st_size <= MAX_COMPRESSED, "Compressed archive exceeds limit")
            source = path.read_bytes()
        require(len(source) <= MAX_COMPRESSED, "Compressed archive exceeds limit")
        with zipfile.ZipFile(io.BytesIO(source)) as archive:
            entries = archive.infolist()
            names = [e.filename for e in entries]
            require(len(names) <= max_files and len(set(names)) == len(names), "Duplicate/excessive archive entries")
            require(all(safe_path(n) and allowed(n) for n in names), "Unexpected/unsafe archive entry")
            require(sum(e.file_size for e in entries) <= max_total, "Decompressed archive exceeds limit")
            for entry in entries:
                require(entry.file_size <= MAX_ENTRY, "Oversized archive entry")
                require(not entry.flag_bits & 1 and not stat.S_ISLNK(entry.external_attr >> 16), "Encrypted/symlink entries forbidden")
                require(entry.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}, "Unsupported compression")
            return {name: archive.read(name) for name in names}
    except ExportValidationError:
        raise
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile, EOFError) as error:
        raise ExportValidationError(f"Invalid ZIP: {error}") from error


def parse_json(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "Duplicate JSON key")
            result[key] = value
        return result
    def invalid(value):
        raise ExportValidationError(f"Non-finite JSON: {value}")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)
    except (ValueError, UnicodeError) as error:
        raise ExportValidationError(f"Invalid JSON: {error}") from error


def zip_bytes(payloads, manifest):
    payloads = dict(payloads)
    manifest = dict(manifest, files=[dict(path=name, sha256=hashlib.sha256(content).hexdigest(), size_bytes=len(content)) for name, content in sorted(payloads.items())])
    payloads["manifest.json"] = json_bytes(manifest)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(payloads.items()):
            require(safe_path(name), "Unsafe generated path")
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compresslevel=6)
    return buffer.getvalue()


def verify_manifest(payloads, kind, *, versions=("1.0.0",)):
    require("manifest.json" in payloads, "Missing manifest.json")
    manifest = parse_json(payloads["manifest.json"])
    require(isinstance(manifest, dict) and manifest.get("bundle_type") == kind, "Wrong bundle type")
    require(manifest.get("schema_version") in versions, "Unsupported result schema version")
    files = manifest.get("files", [])
    require(isinstance(files, list) and all(isinstance(r, dict) for r in files), "Invalid file declarations")
    names = [row.get("path") for row in files]
    require(all(isinstance(name, str) and safe_path(name) for name in names), "Invalid declared file path")
    require(len(names) == len(set(names)) and set(names) == set(payloads)-{"manifest.json"}, "Manifest membership mismatch")
    for row in files:
        content = payloads[row["path"]]
        require(type(row.get("size_bytes")) is int and row["size_bytes"] == len(content), "Payload size mismatch")
        require(row.get("sha256") == hashlib.sha256(content).hexdigest(), "Payload checksum mismatch")
    return manifest


def write_checked(path, content, *, overwrite=False):
    path = Path(path)
    if path.exists() and path.read_bytes() != content and not overwrite:
        raise FileExistsError(f"Refusing to replace different output: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    require(path.read_bytes() == content, "Archive readback differs")
    return path
