"""Preloaded Colab libraries must not prevent installation or cause restart loops."""
from importlib import metadata
import subprocess
import sys
from types import SimpleNamespace

import pytest

from bale_ml.colab_bootstrap import setup_dependencies


def environment(tmp_path, monkeypatch, *, disk="old", live="old"):
    (tmp_path/"constraints-colab.txt").write_text("numpy==required\n")
    versions = {"numpy": disk}
    monkeypatch.setattr(metadata, "version", lambda name: versions[name])
    if live is None:
        monkeypatch.delitem(sys.modules, "numpy", raising=False)
    else:
        monkeypatch.setitem(sys.modules, "numpy", SimpleNamespace(__version__=live))
    calls = []
    def install(command, *, cwd):
        calls.append((command, cwd))
        versions["numpy"] = "required"
    monkeypatch.setattr(subprocess, "check_call", install)
    return versions, calls


def test_preloaded_old_numpy_installs_before_requesting_restart(tmp_path, monkeypatch):
    versions, calls = environment(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="Dependencies are installed.*Restart session"):
        setup_dependencies(tmp_path)
    assert versions["numpy"] == "required"
    assert len(calls) == 1 and calls[0][1] == tmp_path
    assert calls[0][0][-2:] == ["-r", "requirements-colab.txt"]
    # The restarted process loads the newly installed version and must progress.
    monkeypatch.setitem(sys.modules, "numpy", SimpleNamespace(__version__="required"))
    setup_dependencies(tmp_path)
    assert len(calls) == 2


def test_disk_metadata_alone_cannot_hide_stale_loaded_numpy(tmp_path, monkeypatch):
    _, calls = environment(tmp_path, monkeypatch, disk="required", live="old")
    with pytest.raises(RuntimeError, match="loaded old, installed required"):
        setup_dependencies(tmp_path)
    assert len(calls) == 1


def test_clean_kernel_can_install_without_restart(tmp_path, monkeypatch):
    _, calls = environment(tmp_path, monkeypatch, live=None)
    setup_dependencies(tmp_path)
    assert len(calls) == 1


def test_skip_install_does_not_mutate_or_accept_mismatched_environment(tmp_path, monkeypatch):
    _, calls = environment(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError, match="installation is incomplete"):
        setup_dependencies(tmp_path, skip_install=True)
    assert not calls


def test_failed_pip_does_not_proceed_or_request_false_success_restart(tmp_path, monkeypatch):
    environment(tmp_path, monkeypatch)
    def fail(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "pip")
    monkeypatch.setattr(subprocess, "check_call", fail)
    with pytest.raises(subprocess.CalledProcessError):
        setup_dependencies(tmp_path)
