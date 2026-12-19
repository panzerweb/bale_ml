"""Standard-library-only verification of an explicitly trusted source snapshot."""

import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import stat
import zipfile


def setup_dependencies(source_root: Path | str, *, skip_install: bool = False) -> None:
    """Install first, then refuse stale in-memory libraries until a session restart.

    Colab can preload NumPy. A restart before installation cannot fix that mismatch.
    Read live module versions before pip changes the installed distribution metadata.
    """
    from importlib import metadata
    import subprocess
    import sys

    root = Path(source_root)
    pins = dict(line.strip().split("==") for line in (root/"constraints-colab.txt").read_text().splitlines()
                if "==" in line and not line.lstrip().startswith("#"))

    def installed(name):
        try:
            return metadata.version(name)
        except metadata.PackageNotFoundError:
            return None

    before = {name: installed(name) for name in pins}
    loaded = {}
    for name in pins:
        module_name = {"scikit-learn": "sklearn"}.get(name, name.replace("-", "_"))
        if module_name in sys.modules:
            loaded[name] = getattr(sys.modules[module_name], "__version__", before[name])

    if skip_install:
        print("LOCAL VERIFICATION: dependency installation skipped; existing pinned environment checked")
    else:
        print("Installing the verified package and pinned dependencies before checking for a restart...", flush=True)
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements-colab.txt"], cwd=root)

    mismatched = [f"{name}: installed {installed(name)}, required {expected}" for name, expected in pins.items()
                  if installed(name) != expected]
    if mismatched:
        raise RuntimeError("Pinned dependency installation is incomplete: " + "; ".join(mismatched))
    stale = [f"{name} (loaded {live}, installed {pins[name]})" for name, live in loaded.items()
             if live != pins[name] or before[name] != pins[name]]
    if stale:
        raise RuntimeError("Dependencies are installed, but this session still holds old libraries: " + "; ".join(stale)
                           + ". Now choose Runtime > Restart session, then Run all and upload the same source ZIP. "
                           "Use Restart session; do not disconnect and delete the runtime, which removes the installation.")
    print("Pinned dependencies ready; loaded library versions are compatible.")


def unpack_source(source: bytes, expected_sha256: str, target: Path | str) -> Path:
    """The expected archive digest must come from the matching reviewed notebook.

    This function does not install or execute source. The notebook verifies the same
    digest before loading this helper from the archive or allowing pip to run.
    """
    if len(source) > 8*1024**2 or hashlib.sha256(source).hexdigest() != expected_sha256:
        raise ValueError("Source ZIP does not match this notebook; use the matching handoff pair")
    with zipfile.ZipFile(io.BytesIO(source)) as archive:
        entries = archive.infolist()
        names = [entry.filename for entry in entries]
        if len(names) > 256 or len(names) != len(set(names)) or sum(e.file_size for e in entries) > 32*1024**2:
            raise ValueError("Source ZIP size/member limits exceeded")
        for entry in entries:
            name = entry.filename
            path = PurePosixPath(name)
            if (path.is_absolute() or "\\" in name or ":" in name or any(p in {"", ".", ".."} for p in name.split("/"))
                    or entry.file_size > 2*1024**2 or entry.flag_bits & 1 or stat.S_ISLNK(entry.external_attr >> 16)
                    or entry.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}):
                raise ValueError("Unsafe source entry")
        manifest = json.loads(archive.read("source_manifest.json").decode("utf-8"))
        if manifest.get("bundle_type") != "bale_ml_trusted_source" or set(manifest["files"]) != set(names)-{"source_manifest.json"}:
            raise ValueError("Source manifest membership mismatch")
        content = {name: archive.read(name) for name in names}
        for name, digest in manifest["files"].items():
            if hashlib.sha256(content[name]).hexdigest() != digest:
                raise ValueError("Source payload checksum mismatch")
    if Path(target).is_symlink():
        raise ValueError("Source target cannot be a symlink")
    root = Path(target).resolve()
    for name, payload in content.items():
        destination = root.joinpath(*PurePosixPath(name).parts)
        if not destination.resolve().is_relative_to(root) or destination.is_symlink():
            raise ValueError("Source target escapes workspace")
        if destination.exists() and (not destination.is_file() or destination.read_bytes() != payload):
            raise FileExistsError(f"Source target differs; choose a fresh runtime directory: {destination}")
    root.mkdir(parents=True, exist_ok=True)
    for name, payload in content.items():
        destination = root.joinpath(*PurePosixPath(name).parts)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
    return root
