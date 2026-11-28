from pathlib import Path
import subprocess

import pytest
import backup_postgres as module


def test_backup_does_not_put_password_in_command(tmp_path, monkeypatch):
    cert = tmp_path / "ca.crt"
    cert.write_text("test")
    monkeypatch.setenv("PGPASSWORD", "must-not-be-inherited")
    monkeypatch.setattr(module.shutil, "which", lambda name: name)
    calls = []

    def run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        if cmd[0] == "pg_dump":
            Path(cmd[cmd.index("--file") + 1]).write_bytes(b"mock archive")

    monkeypatch.setattr(module.subprocess, "run", run)
    result = module.backup("db.example", "backup.user", cert, tmp_path / "backup")
    assert result.read_bytes() == b"mock archive"
    assert result.suffix == ".dump"
    assert len(calls) == 2
    command, options = calls[0]
    assert "--password" in command
    assert "PGPASSWORD" not in options["env"]
    assert options["env"]["PGSSLMODE"] == "verify-full"
    assert all("public." + table in command for table in module.TABLES)
    assert calls[1][0][0:2] == ["pg_restore", "--list"]
    assert not list(result.parent.glob("*.partial"))


def test_failed_backup_removes_partial(tmp_path, monkeypatch):
    cert = tmp_path / "ca.crt"
    cert.write_text("test")
    monkeypatch.setattr(module.shutil, "which", lambda name: name)

    def fail(cmd, **kwargs):
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(module.subprocess, "run", fail)
    directory = tmp_path / "backup"
    with pytest.raises(subprocess.CalledProcessError):
        module.backup("db.example", "backup.user", cert, directory)
    assert not list(directory.iterdir())
