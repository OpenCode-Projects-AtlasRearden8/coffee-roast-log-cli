import csv
import io

from coffeeroast.cli import main


def _run(db_path, *args):
    return main(["--db", db_path, *args])


def test_full_cli_workflow(db_path, capsys, tmp_path):
    assert _run(db_path, "init") == 0
    assert "Initialized roast log" in capsys.readouterr().out

    assert (
        _run(
            db_path,
            "lot",
            "add",
            "--name",
            "Kenya Nyeri",
            "--origin",
            "Kenya",
            "--weight",
            "1000",
            "--process",
            "washed",
            "--varietal",
            "SL28",
            "--harvest-year",
            "2025",
            "--notes",
            "blackcurrant",
        )
        == 0
    )
    assert "Added lot #1: Kenya Nyeri (1000.0 g)" in capsys.readouterr().out

    assert _run(db_path, "profile", "add", "--name", "City", "--charge-temp", "200") == 0
    assert "Added profile #1: City" in capsys.readouterr().out

    assert (
        _run(
            db_path,
            "roast",
            "add",
            "--lot",
            "1",
            "--charge",
            "250",
            "--drop",
            "212",
            "--date",
            "2026-04-01",
            "--profile",
            "1",
            "--charge-temp",
            "200",
            "--drop-temp",
            "212",
            "--first-crack",
            "480",
            "--total-time",
            "660",
            "--level",
            "City",
            "--notes",
            "blackcurrant",
        )
        == 0
    )
    roast_out = capsys.readouterr().out
    assert "Added roast #1" in roast_out
    assert "Weight loss: 15.2%" in roast_out
    assert "Green remaining for lot #1: 750.0 g" in roast_out

    assert (
        _run(
            db_path,
            "cupping",
            "add",
            "--roast",
            "1",
            "--aroma",
            "8",
            "--flavor",
            "8",
            "--acidity",
            "8",
            "--body",
            "8",
            "--sweetness",
            "8",
            "--aftertaste",
            "8",
            "--balance",
            "8",
            "--overall",
            "8",
            "--cupped-on",
            "2026-04-03",
            "--notes",
            "blackcurrant, cola",
        )
        == 0
    )
    assert "Added cupping #1 for roast #1: 64.0/80" in capsys.readouterr().out

    assert _run(db_path, "roast", "show", "1") == 0
    roast_show_out = capsys.readouterr().out
    assert "Roast #1: Kenya Nyeri on 2026-04-01" in roast_show_out
    assert "Profile: City" in roast_show_out
    assert "Weight: 250.0 g -> 212.0 g (15.2% loss)" in roast_show_out
    assert "First crack: 8:00" in roast_show_out
    assert "Cuppings:" in roast_show_out
    assert "blackcurrant, cola" in roast_show_out

    assert _run(db_path, "cupping", "show", "1") == 0
    cupping_show_out = capsys.readouterr().out
    assert "Cupping #1: roast #1 (Kenya Nyeri) on 2026-04-03" in cupping_show_out
    assert "Aroma: 8.0/10" in cupping_show_out
    assert "Total: 64.0/80" in cupping_show_out
    assert "blackcurrant, cola" in cupping_show_out

    assert _run(db_path, "lot", "show", "1") == 0
    show_out = capsys.readouterr().out
    assert "Lot #1: Kenya Nyeri" in show_out
    assert "Remaining weight: 750.0 g" in show_out
    assert "Roasts logged: 1" in show_out

    assert _run(db_path, "lot", "list") == 0
    assert "Kenya Nyeri" in capsys.readouterr().out
    assert _run(db_path, "profile", "list") == 0
    assert "City" in capsys.readouterr().out
    assert _run(db_path, "roast", "list") == 0
    assert "15.2%" in capsys.readouterr().out
    assert _run(db_path, "cupping", "list") == 0
    assert "blackcurrant, cola" in capsys.readouterr().out

    assert _run(db_path, "suggest", "--lot", "1") == 0
    suggest_out = capsys.readouterr().out
    assert "Next-roast suggestions for Kenya Nyeri" in suggest_out
    assert "1 roast, 1 cupped" in suggest_out
    assert "Confidence: low" in suggest_out

    assert _run(db_path, "summarize", "--lot", "1") == 0
    summary_out = capsys.readouterr().out
    assert "Roast summary for Kenya Nyeri" in summary_out
    assert "1 roast logged; 1 cupped." in summary_out
    assert "Tasting notes:" in summary_out

    export_path = tmp_path / "export.csv"
    assert _run(db_path, "export", "--format", "csv", "--out", str(export_path)) == 0
    assert "Wrote csv export" in capsys.readouterr().out
    rows = list(csv.DictReader(io.StringIO(export_path.read_text(encoding="utf-8"))))
    assert rows[0]["lot"] == "Kenya Nyeri"
    assert rows[0]["weight_loss_pct"] == "15.20"

    markdown_path = tmp_path / "export.md"
    assert (
        _run(db_path, "export", "--format", "markdown", "--out", str(markdown_path))
        == 0
    )
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "## Next-roast suggestions" in markdown
    assert "blackcurrant, cola" in markdown


def test_cli_lot_adjust(db_path, capsys):
    assert (
        _run(
            db_path,
            "lot",
            "add",
            "--name",
            "Test",
            "--origin",
            "Test",
            "--weight",
            "500",
        )
        == 0
    )
    capsys.readouterr()
    assert _run(db_path, "lot", "adjust", "1", "--remaining", "100") == 0
    assert "100.0 g" in capsys.readouterr().out


def test_cli_reports_errors_and_returns_2(db_path, capsys):
    code = _run(db_path, "roast", "add", "--lot", "99", "--charge", "100", "--drop", "85")
    captured = capsys.readouterr()
    assert code == 2
    assert "lot #99 does not exist" in captured.err


def test_cli_rejects_bad_dates(db_path, capsys):
    assert (
        _run(
            db_path,
            "lot",
            "add",
            "--name",
            "Test",
            "--origin",
            "Test",
            "--weight",
            "500",
        )
        == 0
    )
    capsys.readouterr()
    code = _run(
        db_path,
        "roast",
        "add",
        "--lot",
        "1",
        "--charge",
        "250",
        "--drop",
        "210",
        "--date",
        "04/01/2026",
    )
    captured = capsys.readouterr()
    assert code == 2
    assert "YYYY-MM-DD" in captured.err
