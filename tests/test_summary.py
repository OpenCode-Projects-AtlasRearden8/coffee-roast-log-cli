import json

import pytest

from coffeeroast import db, store, summary
from coffeeroast.cli import main


def _seed(conn):
    lot_id = store.add_lot(
        conn,
        name="Colombia Huila",
        origin="Colombia",
        initial_weight_g=2000,
        process="washed",
    )
    first = store.add_roast(
        conn,
        lot_id=lot_id,
        charge_weight_g=250,
        drop_weight_g=212,
        roast_date="2026-03-01",
        notes="caramel finish",
    )
    second = store.add_roast(
        conn,
        lot_id=lot_id,
        charge_weight_g=250,
        drop_weight_g=210,
        roast_date="2026-03-08",
        notes="red apple",
    )
    store.add_cupping(
        conn,
        roast_id=first,
        aroma=7,
        flavor=7,
        acidity=7,
        body=7,
        sweetness=7,
        aftertaste=7,
        balance=7,
        overall=7,
        notes="caramel, cocoa",
    )
    store.add_cupping(
        conn,
        roast_id=second,
        aroma=8,
        flavor=8,
        acidity=7,
        body=7,
        sweetness=8,
        aftertaste=8,
        balance=8,
        overall=8,
        notes="red apple, honey",
    )
    return lot_id


def test_build_local_summary_includes_notes_and_stats(conn):
    lot_id = _seed(conn)
    result = summary.build_local_summary(conn, lot_id)
    assert "Roast summary for Colombia Huila" in result["text"]
    assert "2 roasts logged; 2 cupped" in result["text"]
    assert "Average weight loss" in result["text"]
    assert "Tasting notes:" in result["text"]
    assert "caramel finish" in result["text"]
    assert "red apple, honey" in result["text"]
    assert "Next-roast suggestions:" in result["text"]
    assert len(result["notes"]) == 4


def test_local_summary_filters_notes_to_selected_lot(conn):
    first_lot = _seed(conn)
    second_lot = store.add_lot(
        conn,
        name="Kenya Nyeri",
        origin="Kenya",
        initial_weight_g=1000,
        process="washed",
    )
    roast_id = store.add_roast(
        conn,
        lot_id=second_lot,
        charge_weight_g=250,
        drop_weight_g=210,
        roast_date="2026-03-15",
        notes="blackcurrant only",
    )
    store.add_cupping(
        conn,
        roast_id=roast_id,
        aroma=8,
        flavor=8,
        acidity=8,
        body=8,
        sweetness=8,
        aftertaste=8,
        balance=8,
        overall=8,
        notes="blackcurrant cup",
    )

    first_summary = summary.build_local_summary(conn, first_lot)
    second_summary = summary.build_local_summary(conn, second_lot)
    assert "blackcurrant" not in first_summary["text"]
    assert "blackcurrant" in second_summary["text"]
    assert "red apple" not in second_summary["text"]


def test_summarize_with_llm_success(monkeypatch):
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return json.dumps(
                {"choices": [{"message": {"content": "- Bright and sweet"}}]}
            ).encode("utf-8")

    def fake_urlopen(request, timeout):
        captured["body"] = json.loads(request.data.decode("utf-8"))
        captured["headers"] = dict(request.header_items())
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(summary.urllib.request, "urlopen", fake_urlopen)
    text = summary.summarize_with_llm(
        "local log text",
        endpoint="http://localhost:11434/v1/chat/completions",
        model="test-model",
        api_key="test-token",
        timeout=5,
    )
    assert text == "- Bright and sweet"
    assert captured["body"]["model"] == "test-model"
    assert captured["body"]["stream"] is False
    assert captured["headers"]["Authorization"] == "Bearer test-token"
    assert captured["timeout"] == 5


def test_summarize_with_llm_rejects_non_http_endpoint():
    with pytest.raises(summary.LlmError, match="http or https"):
        summary.summarize_with_llm("text", endpoint="file:///etc/passwd")


def test_summarize_with_llm_rejects_unexpected_response(monkeypatch):
    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            return b"{}"

    monkeypatch.setattr(
        summary.urllib.request,
        "urlopen",
        lambda request, timeout: FakeResponse(),
    )
    with pytest.raises(summary.LlmError, match="unexpected response"):
        summary.summarize_with_llm("text")


def test_llm_settings_reads_environment(monkeypatch):
    monkeypatch.setenv("COFFEE_ROAST_LLM_ENDPOINT", "http://example.test/v1/chat")
    monkeypatch.setenv("COFFEE_ROAST_LLM_MODEL", "tiny-model")
    monkeypatch.setenv("COFFEE_ROAST_API_KEY", "test-env-token")
    settings = summary.llm_settings()
    assert settings["endpoint"] == "http://example.test/v1/chat"
    assert settings["model"] == "tiny-model"
    assert settings["api_key"] == "test-env-token"


def test_cli_llm_failure_falls_back_to_local_summary(
    db_path, monkeypatch, capsys
):
    conn = db.open_db(db_path)
    _seed(conn)
    conn.close()

    def fail(*args, **kwargs):
        raise summary.LlmError("offline test")

    monkeypatch.setattr(summary, "summarize_with_llm", fail)
    code = main(["--db", db_path, "summarize", "--lot", "1", "--llm"])
    captured = capsys.readouterr()
    assert code == 0
    assert "Roast summary for Colombia Huila" in captured.out
    assert "showing local summary instead" in captured.err
