
"""HG-001: conservar la última observación SHN verificable."""

import json
import math
import os
import sqlite3
import threading

from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path


REFERENCE = "Plano Único de Reducción de Sondajes del Río de la Plata"
URL = "https://www.hidro.gov.ar/Oceanografia/AlturasHorarias.asp"

SEED = Path(__file__).with_name("shn_seed.json")
DEFAULT_DB = "/tmp/hydroguard/river.sqlite3"

_LOCK = threading.Lock()
_MEMORY = {}


def parse_date(value):
    try:
        date = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

        if date.tzinfo is None or date.utcoffset() is None:
            return None

        return date

    except (AttributeError, TypeError, ValueError):
        return None


def observation(payload):
    if not isinstance(payload, dict):
        return None

    return parse_date(payload.get("observed_at"))


def number(value):
    if value is None or isinstance(value, bool):
        return None

    try:
        value = float(value)
        return value if math.isfinite(value) else None

    except (TypeError, ValueError, OverflowError):
        return None


def validate_shn(payload, now=None):

    now = now or datetime.now(timezone.utc)
    date = observation(payload)

    if (
        date is None
        or date > now
        or payload.get("source") != "hidro_html"
        or payload.get("station") != "Buenos Aires"
        or payload.get("reference") != REFERENCE
        or payload.get("unit") != "m"
        or number(payload.get("value_m")) is None
    ):
        return None

    level = number(payload["value_m"])

    fetched = (
        payload.get("fetched_at")
        or payload.get("timestamp")
    )

    result = dict(
        source="hidro_html",
        source_name="Servicio de Hidrografía Naval",
        source_url=URL,
        station="Buenos Aires",
        reference=REFERENCE,
        unit="m",
        value_m=level,
        observed_at=payload["observed_at"],
        fetched_at=fetched if parse_date(fetched) else None
    )

    result["timestamp"] = result["fetched_at"]

    previous = parse_date(
        payload.get("previous_observed_at")
    )

    old_level = number(
        payload.get("previous_value_m")
    )

    delta = (
        number(level - old_level)
        if old_level is not None
        else None
    )

    if (
        previous is not None
        and previous < date
        and delta is not None
    ):

        delta = round(delta, 2)

        result.update(
            previous_value_m=old_level,
            previous_observed_at=payload["previous_observed_at"],
            variacion_m=delta,
            interval_hours=round(
                (date - previous).total_seconds() / 3600,
                2
            ),
            tendencia=(
                "crece" if delta > 0
                else "baja" if delta < 0
                else "invariable"
            )
        )

    else:

        result.update(
            previous_value_m=None,
            previous_observed_at=None,
            variacion_m=None,
            interval_hours=None,
            tendencia="sin dato"
        )

    return result


def read_json(path):

    try:
        return validate_shn(
            json.loads(
                Path(path).read_text(encoding="utf-8")
            )
        )

    except (OSError, ValueError):
        return None


def choose(candidates):

    # En caso de empate, conservar el primer dato.

    valid = [
        (name, checked)
        for name, data in candidates
        if (checked := validate_shn(data)) is not None
    ]

    return max(
        valid,
        key=lambda item: observation(item[1]),
        default=(None, None)
    )


def latest_shn(candidates, db_path=None):

    """
    Seleccionar la medición más reciente y conservarla
    ante fallas de comunicación.

    Para persistencia entre despliegues, configurar
    HYDROGUARD_RIVER_DB en un volumen persistente.
    """

    path = str(
        db_path
        or os.environ.get("HYDROGUARD_RIVER_DB")
        or DEFAULT_DB
    )

    candidates = list(candidates)

    with _LOCK:

        options = [
            ("memoria", _MEMORY.get(path)),
            ("semilla", read_json(SEED)),
            *candidates
        ]

        error = None

        try:

            Path(path).parent.mkdir(
                parents=True,
                exist_ok=True
            )

            with closing(
                sqlite3.connect(path, timeout=3)
            ) as db:

                with db:

                    db.execute("""
                        CREATE TABLE IF NOT EXISTS latest (
                            id INTEGER PRIMARY KEY CHECK(id=1),
                            payload TEXT NOT NULL
                        )
                    """)

                    db.execute("BEGIN IMMEDIATE")

                    row = db.execute(
                        "SELECT payload FROM latest WHERE id=1"
                    ).fetchone()

                    stored = None

                    if row:

                        try:
                            stored = json.loads(row[0])

                        except ValueError:
                            pass

                    options.insert(
                        0,
                        ("disco", stored)
                    )

                    origin, data = choose(options)

                    if data is not None and (
                        validate_shn(stored) is None
                        or observation(data) > observation(stored)
                    ):

                        db.execute(
                            """
                            INSERT INTO latest VALUES (1, ?)
                            ON CONFLICT(id)
                            DO UPDATE SET payload=excluded.payload
                            """,
                            (
                                json.dumps(
                                    data,
                                    ensure_ascii=False,
                                    allow_nan=False
                                ),
                            )
                        )

        except (
            OSError,
            sqlite3.Error,
            ValueError,
            TypeError
        ) as exc:

            origin, data = choose(options)
            error = "Caché local: " + str(exc)

        if data is not None:

            _MEMORY[path] = data

            direct = next(
                (
                    validate_shn(value)
                    for name, value in candidates
                    if name == "directo"
                ),
                None
            )

            if (
                direct is not None
                and observation(direct) == observation(data)
                and direct["value_m"] == data["value_m"]
            ):
                origin = "directo"

        return data, origin, error
