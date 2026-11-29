"""Phase 18: our texts in English and Portuguese; external names untouched."""

import re
import string
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from minicop.alerts import AlertEngine, AlertKind
from minicop.api import create_app
from minicop.events import PositionEvent, Track
from minicop.i18n import KIND_NAMES, LANGS, TEMPLATES, Msg, lang_from, render
from minicop.zones import Zone

ORIGIN = {"origin": "http://testserver"}
BOX = [[36.9, -8.5], [36.9, -8.4], [36.81, -8.45]]


def fields(template: str) -> set[str]:
    return {f for _, f, _, _ in string.Formatter().parse(template) if f}


def test_every_text_exists_in_both_languages_with_the_same_parameters():
    assert set(TEMPLATES["en"]) == set(TEMPLATES["pt"])
    for key in TEMPLATES["en"]:
        assert fields(TEMPLATES["en"][key]) == fields(TEMPLATES["pt"][key]), key
    assert {k.value for k in AlertKind} <= set(KIND_NAMES["en"]) == set(KIND_NAMES["pt"])


def test_same_numbers_in_both_languages_and_names_untouched():
    msg = Msg("speeding", {"ship": "NAVIO X", "sog": 14.25, "zone": "Baía de Lagos", "limit": 10})
    en, pt = render(msg, "en"), render(msg, "pt")
    assert en == "NAVIO X at 14.2 kn in Baía de Lagos (limit 10 kn)"
    assert pt == "NAVIO X a 14.2 nós em Baía de Lagos (limite 10 nós)"
    assert re.findall(r"\d+(?:\.\d+)?", en) == re.findall(r"\d+(?:\.\d+)?", pt)


def test_language_choice():
    assert lang_from("pt-PT,pt;q=0.9,en;q=0.8") == "pt"
    assert lang_from("en-GB,pt;q=0.9") == "en"
    assert lang_from(None) == lang_from("") == lang_from("fr") == "en"


def test_an_alert_renders_in_each_language_from_one_record():
    engine = AlertEngine([Zone(name="Watch box", kind="watch", alert_on_entry=True, polygon=BOX)])
    t = Track(
        mmsi=1,
        ship_name="SHIP",
        latitude=36.88,
        longitude=-8.45,
        sog=5,
        cog=90,
        true_heading=511,
        navigational_status=0,
        last_seen=datetime(2026, 11, 29, tzinfo=UTC),
    )
    (alert,) = engine.on_track(t)
    assert alert.message == "SHIP entered Watch box"  # English by default
    pt = alert.localized("pt")
    assert pt.message == "SHIP entrou em Watch box"
    assert pt.reasons == ["entrou numa área (+20)", "dentro da área de vigilância Watch box (+10)"]
    for lang in LANGS:
        assert alert.localized(lang).priority == alert.priority


def test_the_api_and_live_answer_in_the_requested_language():
    app = create_app(ingest=False, zones=[], bathymetry=None)
    with TestClient(app) as c:
        c.post("/zones", json={"name": "Baía", "kind": "watch", "polygon": BOX})
        r = c.post(
            "/zones",
            json={"name": "Baía", "kind": "watch", "polygon": BOX},
            headers={"accept-language": "pt-PT"},
        )
        assert r.status_code == 409 and r.json()["detail"] == 'Já existe uma área chamada "Baía"'
        r = c.post("/zones", json={"name": "Baía", "kind": "watch", "polygon": BOX})
        assert r.json()["detail"] == 'An area called "Baía" already exists'  # default English

        async def feed():
            rt = app.state.runtime
            await rt.events.put(
                PositionEvent(
                    mmsi=9,
                    latitude=36.87,
                    longitude=-8.45,
                    sog=5,
                    cog=90,
                    true_heading=511,
                    navigational_status=0,
                    ship_name="NEWCOMER",
                    received_at=datetime(2026, 11, 29, 9, tzinfo=UTC),
                )
            )
            await rt.events.join()

        with (
            c.websocket_connect("/live?lang=pt", headers=ORIGIN) as ws_pt,
            c.websocket_connect("/live", headers=ORIGIN) as ws_en,
        ):
            ws_pt.receive_json(), ws_en.receive_json()  # snapshots
            c.portal.call(feed)

            def next_alert(ws):
                while (m := ws.receive_json())["type"] != "alert":
                    pass
                return m["alert"]

            assert next_alert(ws_pt)["message"] == "NEWCOMER entrou em Baía"
            assert next_alert(ws_en)["message"] == "NEWCOMER entered Baía"
        assert c.get("/alerts", headers={"accept-language": "pt"}).json()[0]["message"] == (
            "NEWCOMER entrou em Baía"
        )


def test_an_alert_survives_json_and_renders_in_portuguese():
    """What /live does: the hub's JSON copy is rebuilt and re-rendered per client.
    (A message nested inside another did not survive this round trip.)"""
    from minicop.alerts import Alert

    names = ", ".join(f"S{i}" for i in range(5))
    engine = AlertEngine([])
    t = Track(
        mmsi=1,
        ship_name="S0",
        latitude=38.7,
        longitude=-9.4,
        sog=0,
        cog=360,
        true_heading=511,
        navigational_status=0,
        last_seen=datetime(2026, 11, 29, tzinfo=UTC),
    )
    a = engine.record(
        AlertKind.COVERAGE_LOST,
        t,
        t.last_seen,
        Msg(
            "coverage_lost_more",
            {"where": "38.7N 9.4W", "count": 8, "spread": 76.0, "names": names, "more": 3},
        ),
    )
    again = Alert(**a.model_dump(mode="json")).localized("pt")
    assert again.message == (
        "Cobertura perdida perto de 38.7N 9.4W: 8 navios ficaram em silêncio em 76 s "
        "(S0, S1, S2, S3, S4 e mais 3)"
    )
