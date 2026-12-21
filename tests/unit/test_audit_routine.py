"""Tests for ``pipenv.routines.audit.do_audit``."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest

from pipenv.routines import audit


@pytest.fixture
def audit_project():
    proj = mock.MagicMock()
    proj.s.is_quiet.return_value = True
    return proj


def test_audit_exits_non_zero_when_pip_audit_is_not_installed(
    monkeypatch, audit_project
):
    monkeypatch.setattr(audit, "is_pip_audit_installed", lambda *a, **kw: False)
    monkeypatch.setattr(audit, "install_pip_audit", lambda *a, **kw: False)
    run = mock.MagicMock()
    monkeypatch.setattr(audit.subprocess, "run", run)

    with pytest.raises(SystemExit) as exc:
        audit.do_audit(audit_project, system=True, quiet=True)

    assert exc.value.code == 1
    run.assert_not_called()


def test_audit_exits_non_zero_when_pip_audit_is_missing_after_install(
    monkeypatch, audit_project
):
    # Not found before the install, still not found after it "succeeded".
    monkeypatch.setattr(audit, "is_pip_audit_installed", lambda *a, **kw: False)
    monkeypatch.setattr(audit, "install_pip_audit", lambda *a, **kw: True)
    run = mock.MagicMock()
    monkeypatch.setattr(audit.subprocess, "run", run)

    with pytest.raises(SystemExit) as exc:
        audit.do_audit(audit_project, system=True, quiet=True)

    assert exc.value.code == 1
    run.assert_not_called()


def test_locked_audit_quotes_editable_path_with_spaces(
    monkeypatch, tmp_path, audit_project
):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "local widget").mkdir()
    widget = {"path": "./local widget", "editable": True, "extras": ["cli"]}
    audit_project.lockfile.load_primary.return_value = {
        "default": {
            "six": {"version": "==1.17.0", "markers": "python_version >= '3.11'"}
        },
        "develop": {"widget": widget},
    }
    monkeypatch.setattr(audit, "is_pip_audit_installed", lambda *a, **kw: True)
    lines = []

    def run(cmd, **kwargs):
        requirements = Path(cmd[cmd.index("-r") + 1])
        lines.extend(requirements.read_text().splitlines())
        return mock.Mock(returncode=0)

    monkeypatch.setattr(audit.subprocess, "run", run)
    with pytest.raises(SystemExit) as exc:
        audit.do_audit(audit_project, system=True, quiet=True, use_lockfile=True)

    assert exc.value.code == 0
    assert lines == ["six==1.17.0; python_version >= '3.11'", '-e "./local widget[cli]"']
