import csv
import io
import json
import sys
from pathlib import Path

import pytest
import yaml

from ghdcbot.cli import main


@pytest.mark.parametrize("destination", ["stdout", "file", "text-only"])
@pytest.mark.parametrize("count", [0, 1])
def test_csv_record_terminators(tmp_path, monkeypatch, destination, count):
    config = yaml.safe_load((Path(__file__).parents[1] / "config/example.yaml").read_text())
    config["runtime"]["data_dir"] = str(tmp_path)
    config["github"]["token"] = config["discord"]["token"] = "offline-fixture"
    config_path = tmp_path / "config.yaml"
    config_path.write_text(yaml.safe_dump(config))
    event = {"event_type": "sync", "actor_id": "café", "actor_type": "discord_user"}
    (tmp_path / "audit_events.jsonl").write_text((json.dumps(event) + "\n") * count)
    argv = ["ghdcbot", "--config", str(config_path), "export-audit", "--format", "csv"]
    output = tmp_path / "out.csv"
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="utf-8", newline="\r\n")
    if destination == "file":
        argv.extend(["--output", str(output)])
        original_open = Path.open

        def windows_open(path, mode="r", buffering=-1, encoding=None, errors=None, newline=None):
            if path == output and mode == "w" and newline is None:
                newline = "\r\n"
            return original_open(path, mode, buffering, encoding, errors, newline)

        monkeypatch.setattr(Path, "open", windows_open)
    elif destination == "text-only":
        stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    monkeypatch.setattr(sys, "argv", argv)

    main()

    stream.flush()
    if destination == "file":
        data = output.read_bytes()
    elif destination == "text-only":
        data = stream.getvalue().encode("utf-8")
    else:
        data = raw.getvalue()
    expected = "ts,event_type,github_user,discord_user_id,repo,target,details\r\n"
    expected += ",sync,,café,,,{}\r\n" * count
    assert data == expected.encode("utf-8")
    assert len(list(csv.reader(io.StringIO(data.decode("utf-8"), newline="")))) == count + 1
