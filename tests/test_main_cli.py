import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import CS333_FinalProject


def test_main_exits_early_when_connection_fails(monkeypatch, capsys):
    mock_db = MagicMock()
    mock_db.connect.return_value = False
    monkeypatch.setattr(
        CS333_FinalProject,
        "DatabaseManager",
        lambda dbname, user, password: mock_db,
    )

    CS333_FinalProject.main()

    mock_db.connect.assert_called_once()
    mock_db.get_stats.assert_not_called()
    captured = capsys.readouterr()
    assert "Failed to connect to database. Exiting." in captured.out


def test_main_stats_option_and_exit(monkeypatch, capsys):
    inputs = iter(["2", "7"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    mock_db = MagicMock()
    mock_db.connect.return_value = True
    monkeypatch.setattr(
        CS333_FinalProject,
        "DatabaseManager",
        lambda dbname, user, password: mock_db,
    )

    CS333_FinalProject.main()

    mock_db.connect.assert_called_once()
    mock_db.get_stats.assert_called_once()
    mock_db.close.assert_called_once()
    captured = capsys.readouterr()
    assert "--- Main Menu ---" in captured.out
    assert "Exiting program..." in captured.out