"""Our own user-facing texts in English and Portuguese (phase 18).

Alerts, priority reasons and user-facing API errors are kept as a `Msg`: a
template key plus its parameters (numbers, names). The text is rendered when
it is sent, in the language the request asked for. Names that come from
outside (ships, ports, areas the operator typed) are parameters and are never
translated; only our sentence around them is.

Templates use str.format; numbers keep the same format in both languages so the
two texts always say the same thing. A test checks every key exists in both.
"""

from typing import Any, Literal, NamedTuple

Lang = Literal["en", "pt"]
LANGS: tuple[Lang, ...] = ("en", "pt")


class Msg(NamedTuple):
    key: str
    params: dict[str, Any] = {}


TEMPLATES: dict[Lang, dict[str, str]] = {
    "en": {
        # ---- alerts ----
        "enter": "{ship} entered {zone}",
        "exit": "{ship} left {zone}",
        "speeding": "{ship} at {sog:.1f} kn in {zone} (limit {limit:g} kn)",
        "dark": "{ship} went dark inside {zone}",
        "spoofing": "{ship}: {jumps} impossible position jumps in {window:g} min "
        "(spoofing or a duplicate MMSI?)",
        "reappeared": "{ship} reappeared after {minutes:.0f} min without AIS, {dist:.1f} nm "
        "from where it vanished (implied {speed:.1f} kn)",
        "loitering": "{ship} loitering: moved {travel:.1f} nm in {minutes:.0f} min "
        "but stayed within {radius:.2f} nm",
        "rendezvous": "{ship} and {other} within {dist:.2f} nm, both under {speed:g} kn, "
        "for {minutes:.0f} min (possible transfer)",
        "coverage_lost": "Coverage lost near {where}: {count} ships went silent "
        "within {spread:.0f} s ({names})",
        "coverage_lost_more": "Coverage lost near {where}: {count} ships went silent "
        "within {spread:.0f} s ({names} and {more} more)",
        "coverage_restored": "Coverage restored near {where} after {minutes:.0f} min "
        "({back} of {total} ships back)",
        "dark_vessel_moving": "Non-cooperative contact {id}: {detections} sensor detections, "
        "no AIS, ~{sog:.0f} kn heading {cog:.0f}° (SIMULATED sensor)",
        "dark_vessel_still": "Non-cooperative contact {id}: {detections} sensor detections, "
        "no AIS, speed not yet known (SIMULATED sensor)",
        "dark_in_zone": "Non-cooperative contact {id} inside {zone} (SIMULATED sensor)",
        "type_mismatch": "{ship}: declared {type} vessel, but its behaviour has been "
        "compatible with trawling for {minutes:.0f} min (mostly {low:g}-{high:g} kn).",
        "static_too_deep": "{ship}: declared AIS data looks wrong, declared draught "
        "{draught:.1f} m is deeper than any ship afloat (the largest tankers draw ~24.5 m).",
        "static_passenger": "{ship}: declared AIS data looks wrong, declared draught "
        "{draught:.1f} m for a passenger vessel (the largest cruise ships draw ~10 m).",
        "impossible_position": "{ship}: impossible position, declared draught {draught:.1f} m, "
        "sea depth ~{depth:.0f} m (more than {margin:g} m deeper than the sea). "
        "Aground, or a wrong/spoofed position.",
        # ---- priority reasons ----
        "reason_base": "{kind} (+{points})",
        "reason_restricted": "inside restricted area {zone} (+{points})",
        "reason_watch": "inside watch area {zone} (+{points})",
        "reason_trawling": "behaviour compatible with trawling (+{points})",
        # ---- API errors shown to the operator ----
        "err_login_required": "Login required",
        "err_wrong_password": "Wrong password",
        "err_too_many_logins": "Too many failed logins: wait a minute",
        "err_area_exists": 'An area called "{name}" already exists',
        "err_area_not_found": 'No drawn area called "{name}"',
        "err_area_fixed": "Only areas drawn on the map can be deleted",
        "err_busy_create": "Busy: the area was not created, try again",
        "err_busy_delete": "Busy: the area was not deleted, try again",
        "err_db": "Database unavailable: {error}",
        "err_area_saved_db": "Area not saved, database unavailable: {error}",
        "err_no_db": "No database configured (DATABASE_URL); live history only",
        "poly_few_points": "An area needs at least 3 points",
        "poly_distinct": "An area needs at least 3 different points",
        "poly_crossing": "The area's edges cross or touch each other; draw it without crossings",
        "poly_line": "The area's points are in a line; draw an area that encloses something",
        "poly_outside_point": "Point {lat:.4f}, {lon:.4f} is outside the monitored area ({area})",
        "poly_outside_edge": "An edge leaves the monitored area ({area}) near {lat:.4f}, {lon:.4f}",
    },
    "pt": {
        "enter": "{ship} entrou em {zone}",
        "exit": "{ship} saiu de {zone}",
        "speeding": "{ship} a {sog:.1f} nós em {zone} (limite {limit:g} nós)",
        "dark": "{ship} deixou de transmitir dentro de {zone}",
        "spoofing": "{ship}: {jumps} saltos de posição impossíveis em {window:g} min "
        "(spoofing ou MMSI duplicado?)",
        "reappeared": "{ship} reapareceu após {minutes:.0f} min sem AIS, a {dist:.1f} mn "
        "de onde desapareceu (velocidade implícita {speed:.1f} nós)",
        "loitering": "{ship} a pairar: percorreu {travel:.1f} mn em {minutes:.0f} min "
        "mas ficou num raio de {radius:.2f} mn",
        "rendezvous": "{ship} e {other} a menos de {dist:.2f} mn, ambos abaixo de {speed:g} nós, "
        "durante {minutes:.0f} min (possível transbordo)",
        "coverage_lost": "Cobertura perdida perto de {where}: {count} navios ficaram em silêncio "
        "em {spread:.0f} s ({names})",
        "coverage_lost_more": "Cobertura perdida perto de {where}: {count} navios ficaram em "
        "silêncio em {spread:.0f} s ({names} e mais {more})",
        "coverage_restored": "Cobertura reposta perto de {where} após {minutes:.0f} min "
        "({back} de {total} navios de volta)",
        "dark_vessel_moving": "Contacto não cooperativo {id}: {detections} deteções do sensor, "
        "sem AIS, ~{sog:.0f} nós, rumo {cog:.0f}° (sensor SIMULADO)",
        "dark_vessel_still": "Contacto não cooperativo {id}: {detections} deteções do sensor, "
        "sem AIS, velocidade ainda desconhecida (sensor SIMULADO)",
        "dark_in_zone": "Contacto não cooperativo {id} dentro de {zone} (sensor SIMULADO)",
        "type_mismatch": "{ship}: tipo declarado {type}, mas o comportamento é compatível com "
        "arrasto há {minutes:.0f} min (sobretudo {low:g}-{high:g} nós).",
        "static_too_deep": "{ship}: os dados AIS declarados parecem errados, calado declarado de "
        "{draught:.1f} m, mais fundo do que qualquer navio (os maiores petroleiros têm ~24,5 m).",
        "static_passenger": "{ship}: os dados AIS declarados parecem errados, calado declarado de "
        "{draught:.1f} m num navio de passageiros (os maiores navios de cruzeiro têm ~10 m).",
        "impossible_position": "{ship}: posição impossível, calado declarado de {draught:.1f} m, "
        "profundidade ~{depth:.0f} m (mais de {margin:g} m acima do fundo). "
        "Encalhado, ou posição errada/falsificada.",
        "reason_base": "{kind} (+{points})",
        "reason_restricted": "dentro da área restrita {zone} (+{points})",
        "reason_watch": "dentro da área de vigilância {zone} (+{points})",
        "reason_trawling": "comportamento compatível com arrasto (+{points})",
        "err_login_required": "É preciso iniciar sessão",
        "err_wrong_password": "Palavra-passe errada",
        "err_too_many_logins": "Demasiadas tentativas falhadas: espere um minuto",
        "err_area_exists": 'Já existe uma área chamada "{name}"',
        "err_area_not_found": 'Não há nenhuma área desenhada chamada "{name}"',
        "err_area_fixed": "Só se podem apagar áreas desenhadas no mapa",
        "err_busy_create": "Ocupado: a área não foi criada, tente de novo",
        "err_busy_delete": "Ocupado: a área não foi apagada, tente de novo",
        "err_db": "Base de dados indisponível: {error}",
        "err_area_saved_db": "Área não gravada, base de dados indisponível: {error}",
        "err_no_db": "Sem base de dados configurada (DATABASE_URL); só histórico ao vivo",
        "poly_few_points": "Uma área precisa de pelo menos 3 pontos",
        "poly_distinct": "Uma área precisa de pelo menos 3 pontos diferentes",
        "poly_crossing": "Os lados da área cruzam-se ou tocam-se; desenhe-a sem cruzamentos",
        "poly_line": "Os pontos da área estão em linha; desenhe uma área que delimite algo",
        "poly_outside_point": "O ponto {lat:.4f}, {lon:.4f} está fora da zona monitorizada "
        "({area})",
        "poly_outside_edge": "Um lado sai da zona monitorizada ({area}) perto de "
        "{lat:.4f}, {lon:.4f}",
    },
}

# Alert kind names, used in the priority reasons.
KIND_NAMES: dict[Lang, dict[str, str]] = {
    "en": {
        "enter": "entered area",
        "exit": "left area",
        "speeding": "speeding",
        "dark": "went dark",
        "loitering": "loitering",
        "rendezvous": "rendezvous",
        "reappeared": "reappeared",
        "spoofing": "spoofing",
        "coverage_lost": "coverage lost",
        "coverage_restored": "coverage restored",
        "dark_vessel": "dark vessel",
        "dark_in_zone": "dark contact in an area",
        "impossible_position": "impossible position",
        "implausible_static": "implausible declared data",
        "type_mismatch": "type mismatch",
    },
    "pt": {
        "enter": "entrou numa área",
        "exit": "saiu de uma área",
        "speeding": "excesso de velocidade",
        "dark": "deixou de transmitir",
        "loitering": "a pairar",
        "rendezvous": "encontro no mar",
        "reappeared": "reapareceu",
        "spoofing": "spoofing",
        "coverage_lost": "cobertura perdida",
        "coverage_restored": "cobertura reposta",
        "dark_vessel": "contacto sem AIS",
        "dark_in_zone": "contacto sem AIS numa área",
        "impossible_position": "posição impossível",
        "implausible_static": "dados declarados implausíveis",
        "type_mismatch": "tipo incoerente",
    },
}

# Ship type labels (ours, from the ITU table), as used inside sentences.
TYPE_NAMES: dict[Lang, dict[str, str]] = {
    "en": {"Cargo": "cargo", "Tanker": "tanker"},
    "pt": {"Cargo": "carga", "Tanker": "petroleiro"},
}


def render(msg: Msg, lang: Lang = "en") -> str:
    """The text of a message in `lang`. Parameters are flat (numbers, names):
    alerts go through JSON before being re-rendered. A few keys get our labels."""
    params = dict(msg.params)
    if "kind" in params:
        params["kind"] = KIND_NAMES[lang].get(params["kind"], params["kind"])
    if "type" in params:
        params["type"] = TYPE_NAMES[lang].get(params["type"], str(params["type"]).lower())
    return TEMPLATES[lang][msg.key].format(**params)


def lang_from(value: str | None) -> Lang:
    """Pick a language from an Accept-Language header or a ?lang= value:
    Portuguese if it is the first preference, else English (the default)."""
    first = (value or "").split(",")[0].strip().lower()
    return "pt" if first.startswith("pt") else "en"
