
import math
import os
import time
import unicodedata

from datetime import datetime, timedelta, timezone
from io import StringIO

import pandas as pd
import requests


OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"
PREFECTURA_URL = "https://contenidosweb.prefecturanaval.gob.ar/alturas/"

CACHE_URL_DEFAULT = (
    "https://raw.githubusercontent.com/hsbruzzi/hydroguard/"
    "main/cache/prefectura_latest.json"
)

LAT = -34.684
LON = -58.342

DEFAULT_ALERTA_M = None
DEFAULT_EVACUACION_M = None


def _to_float(value):

    if value is None or isinstance(value, bool):
        return None

    try:
        number = float(str(value).strip().replace(",", "."))
        return number if math.isfinite(number) else None

    except (TypeError, ValueError):
        return None


def _nonnegative(value):

    number = _to_float(value)

    return number if number is not None and number >= 0 else None


def _rounded(value):

    return round(value, 1) if value is not None else None


def _norm_text(s):

    s = unicodedata.normalize("NFKD", str(s).strip())

    s = "".join(
        ch for ch in s
        if not unicodedata.combining(ch)
    )

    s = s.lower().replace(".", " ").replace("/", " ").replace("_", " ")

    return " ".join(s.split())


def _find_col(df, candidates):

    norm_map = {
        _norm_text(c): c
        for c in df.columns
    }

    for cand in candidates:
        for norm_name, real_name in norm_map.items():

            if _norm_text(cand) in norm_name:
                return real_name

    return None


def _fecha_con_zona(value):

    if not isinstance(value, str) or not value.strip():
        return None

    try:

        fecha = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        if fecha.tzinfo is None or fecha.utcoffset() is None:
            return None

        return fecha

    except ValueError:
        return None


def _metadatos_rio(payload):

    medicion = _fecha_con_zona(
        payload.get("observed_at")
    )

    anterior = _fecha_con_zona(
        payload.get("previous_observed_at")
    )

    consulta = _fecha_con_zona(
        payload.get("fetched_at")
    )

    if consulta is None:
        consulta = _fecha_con_zona(
            payload.get("timestamp")
        )

    ahora = datetime.now(timezone.utc)

    antiguedad = None

    if medicion is not None:

        minutos = (
            ahora - medicion
        ).total_seconds() / 60

        if minutos >= 0:
            antiguedad = round(minutos, 1)

    intervalo = None

    if medicion is not None and anterior is not None:

        horas = (
            medicion - anterior
        ).total_seconds() / 3600

        if horas > 0:
            intervalo = round(horas, 2)

    return {
        "river_observed_at": (
            medicion.isoformat()
            if medicion is not None
            else None
        ),
        "river_previous_observed_at": (
            anterior.isoformat()
            if anterior is not None
            else None
        ),
        "river_fetched_at": (
            consulta.isoformat()
            if consulta is not None
            else None
        ),
        "river_age_minutes": antiguedad,
        "river_interval_hours": intervalo,
        "river_source_name": payload.get("source_name"),
        "river_source_url": payload.get("source_url"),
        "river_reference": payload.get("reference"),
        "river_unit": payload.get("unit") or "m",
    }


# =========================================================
# PROVEEDOR METEOROLÓGICO OPEN-METEO
# =========================================================


def grados_a_cardinal(deg):

    dirs = [
        "N", "NNE", "NE", "ENE",
        "E", "ESE", "SE", "SSE",
        "S", "SSO", "SO", "OSO",
        "O", "ONO", "NO", "NNO",
    ]

    return dirs[
        int((deg + 11.25) / 22.5) % 16
    ]


def weather_code_text(code):

    mapping = {
        0: "Despejado",
        1: "Mayormente despejado",
        2: "Parcialmente nublado",
        3: "Nublado",
        45: "Niebla",
        48: "Niebla con escarcha",
        51: "Llovizna débil",
        53: "Llovizna moderada",
        55: "Llovizna intensa",
        61: "Lluvia débil",
        63: "Lluvia moderada",
        65: "Lluvia intensa",
        71: "Nieve débil",
        73: "Nieve moderada",
        75: "Nieve intensa",
        80: "Chaparrones débiles",
        81: "Chaparrones moderados",
        82: "Chaparrones intensos",
        95: "Tormenta",
        96: "Tormenta con granizo débil",
        99: "Tormenta con granizo intenso",
    }

    return mapping.get(
        code,
        "Condición no especificada"
    )


def _provider_time(value, offset_seconds):

    if not isinstance(value, str) or not value.strip():
        return None

    try:

        dt = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

        if dt.tzinfo is None or dt.utcoffset() is None:

            offset = _to_float(offset_seconds)

            if offset is None or abs(offset) >= 86400:
                return None

            dt = dt.replace(
                tzinfo=timezone(
                    timedelta(seconds=offset)
                )
            )

        return dt

    except (TypeError, ValueError, OverflowError):
        return None


def _sum_precipitation_last_hours(
    hourly_times,
    hourly_precip,
    current_time,
    hours
):

    if current_time is None:
        return None, None

    end = current_time.replace(
        minute=0,
        second=0,
        microsecond=0
    )

    expected = {
        end - timedelta(hours=i)
        for i in range(hours)
    }

    samples = {}

    offset = current_time.utcoffset().total_seconds()

    for i, raw_time in enumerate(hourly_times):

        dt = _provider_time(
            raw_time,
            offset
        )

        if dt not in expected:
            continue

        if dt in samples:
            return None, None

        value = (
            _nonnegative(hourly_precip[i])
            if i < len(hourly_precip)
            else None
        )

        if value is None:
            return None, None

        samples[dt] = value

    if set(samples) != expected:
        return None, None

    values = list(samples.values())

    return (
        round(sum(values), 1),
        round(max(values), 1)
    )


def fetch_weather():

    params = {
        "latitude": LAT,
        "longitude": LON,
        "current": (
            "precipitation,"
            "wind_speed_10m,"
            "wind_direction_10m"
        ),
        "hourly": "precipitation",
        "daily": (
            "weather_code,"
            "temperature_2m_max,"
            "temperature_2m_min,"
            "precipitation_sum,"
            "precipitation_probability_max"
        ),
        "forecast_days": 5,
        "past_hours": 73,
        "timezone": "America/Argentina/Buenos_Aires",
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
    }

    r = requests.get(
        OPEN_METEO_URL,
        params=params,
        timeout=10
    )

    r.raise_for_status()

    data = r.json()

    current = data.get("current") or {}
    hourly = data.get("hourly") or {}
    daily = data.get("daily") or {}

    current_time = _provider_time(
        current.get("time"),
        data.get("utc_offset_seconds")
    )

    lluvia_actual = _nonnegative(
        current.get("precipitation")
    )

    viento = _nonnegative(
        current.get("wind_speed_10m")
    )

    direccion = _to_float(
        current.get("wind_direction_10m")
    )

    if direccion is not None and not 0 <= direccion <= 360:
        direccion = None

    hourly_times = hourly.get("time") or []
    hourly_precip = hourly.get("precipitation") or []

    lluvia_24h, intensidad_24h = (
        _sum_precipitation_last_hours(
            hourly_times,
            hourly_precip,
            current_time,
            24
        )
    )

    lluvia_72h, _ = (
        _sum_precipitation_last_hours(
            hourly_times,
            hourly_precip,
            current_time,
            72
        )
    )

    def daily_value(key, index):

        values = daily.get(key) or []

        return (
            values[index]
            if index < len(values)
            else None
        )

    pronostico_5dias = []

    for i, day in enumerate(
        (daily.get("time") or [])[:5]
    ):

        code = _to_float(
            daily_value("weather_code", i)
        )

        code = (
            int(code)
            if code is not None and code.is_integer()
            else None
        )

        probability = _to_float(
            daily_value(
                "precipitation_probability_max",
                i
            )
        )

        if (
            probability is not None
            and not 0 <= probability <= 100
        ):
            probability = None

        pronostico_5dias.append({

            "fecha": day,
            "weather_code": code,
            "condicion": weather_code_text(code),

            "temp_max_c": _to_float(
                daily_value("temperature_2m_max", i)
            ),

            "temp_min_c": _to_float(
                daily_value("temperature_2m_min", i)
            ),

            "lluvia_mm": _nonnegative(
                daily_value("precipitation_sum", i)
            ),

            "prob_lluvia_pct": probability,
        })

    return {

        "lluvia_actual_mm": _rounded(lluvia_actual),
        "lluvia_24h_mm": lluvia_24h,
        "intensidad_mm_h": intensidad_24h,
        "lluvia_3dias_mm": lluvia_72h,
        "viento_kmh": _rounded(viento),

        "direccion_viento": (
            grados_a_cardinal(direccion)
            if direccion is not None
            else None
        ),

        "weather_source": (
            "Open-Meteo (modelo meteorológico)"
        ),

        "weather_observed_at": (
            current_time.isoformat()
            if current_time is not None
            else None
        ),

        "weather_fetched_at": (
            datetime.now(timezone.utc).isoformat()
        ),

        "weather_data_kind": "modelo meteorológico",

        "weather_hourly_end_at": (
            current_time.replace(
                minute=0,
                second=0,
                microsecond=0
            ).isoformat()
            if current_time is not None
            else None
        ),

        "weather_current_interval_seconds": (
            _nonnegative(current.get("interval"))
        ),

        "pronostico_5dias": pronostico_5dias,
    }


# =========================================================
# PROVEEDORES HIDROMÉTRICOS ANTERIORES
# Conservados por compatibilidad.
# =========================================================


def fetch_river_from_cache():

    url = os.getenv(
        "PREFECTURA_CACHE_URL",
        CACHE_URL_DEFAULT
    )

    sep = "&" if "?" in url else "?"

    url += sep + "t=" + str(int(time.time()))

    r = requests.get(
        url,
        timeout=8,
        headers={
            "User-Agent": "Mozilla/5.0 HydroGuard"
        }
    )

    r.raise_for_status()

    payload = r.json()

    nivel = _to_float(
        payload.get("nivel_rio_m")
    )

    if nivel is None:
        nivel = _to_float(
            payload.get("value_m")
        )

    resultado = {

        "nivel_rio_m": nivel,

        "river_previous_value_m": _to_float(
            payload.get("previous_value_m")
        ),

        "river_variacion_m": _to_float(
            payload.get("variacion_m")
        ),

        "river_tendencia": payload.get("tendencia"),
        "river_estado": payload.get("estado"),

        "river_source": (
            payload.get("source")
            or "github_cache_json"
        ),

        "river_site_name": (
            payload.get("station")
            or "Buenos Aires"
        ),

        "alerta_rio_m": (
            _to_float(payload.get("alerta_rio_m"))
            or DEFAULT_ALERTA_M
        ),

        "evacuacion_rio_m": (
            _to_float(payload.get("evacuacion_rio_m"))
            or DEFAULT_EVACUACION_M
        ),

        "thresholds_source": (
            "cache_json_default_thresholds"
        ),

        "river_errors": [],
    }

    resultado.update(
        _metadatos_rio(payload)
    )

    return resultado


def fetch_river_prefectura_direct():

    try:

        resp = requests.get(
            PREFECTURA_URL,
            timeout=12,
            headers={
                "User-Agent": "Mozilla/5.0",
                "Accept-Language": "es-AR,es;q=0.9,en;q=0.8",
            },
        )

        resp.raise_for_status()

        tablas = pd.read_html(
            StringIO(resp.text)
        )

        selected_df = None
        selected_cols = None

        for tabla in tablas:

            df = tabla.copy()

            df.columns = [
                " ".join(str(c).split())
                for c in df.columns
            ]

            cols = {
                "puerto": _find_col(df, ["Puerto"]),
                "rio": _find_col(df, ["Rio", "Río"]),
                "ult": _find_col(
                    df,
                    [
                        "Ult registro",
                        "Ult. registro",
                        "Ultimo registro"
                    ]
                ),
                "alerta": _find_col(df, ["Alerta"]),
                "evac": _find_col(
                    df,
                    ["Evacuacion", "Evacuación"]
                ),
                "estado": _find_col(df, ["Estado"]),
                "variacion": _find_col(
                    df,
                    ["Variacion", "Variación"]
                ),
            }

            if all(
                cols[k] is not None
                for k in ["puerto", "rio", "ult"]
            ):

                selected_df = df
                selected_cols = cols

                break

        if selected_df is None:
            raise RuntimeError(
                "No encontré tabla válida"
            )

        df = selected_df

        fila = df[
            df[selected_cols["puerto"]]
            .astype(str)
            .str.upper()
            .str.contains("BUENOS AIRES", na=False)
            & df[selected_cols["rio"]]
            .astype(str)
            .str.upper()
            .str.contains("PLATA", na=False)
        ]

        if fila.empty:
            raise RuntimeError(
                "No encontré fila BUENOS AIRES / DE LA PLATA"
            )

        row = fila.iloc[0]

        def valor(clave):

            columna = selected_cols[clave]

            return (
                row.get(columna)
                if columna is not None
                else None
            )

        alerta = _to_float(valor("alerta"))
        evacuacion = _to_float(valor("evac"))
        estado = valor("estado")

        resultado = {

            "nivel_rio_m": _to_float(valor("ult")),

            "river_variacion_m": _to_float(
                valor("variacion")
            ),

            "river_tendencia": None,

            "river_estado": (
                str(estado).strip().upper()
                if estado is not None
                else None
            ),

            "river_source": "prefectura_direct",

            "river_site_name": (
                "Buenos Aires / De la Plata"
            ),

            "alerta_rio_m": (
                alerta
                if alerta is not None
                else DEFAULT_ALERTA_M
            ),

            "evacuacion_rio_m": (
                evacuacion
                if evacuacion is not None
                else DEFAULT_EVACUACION_M
            ),

            "thresholds_source": "prefectura_direct",

            "river_errors": [],
        }

        import re

        fechas = []

        meses = {
            m: i for i, m in enumerate(
                [
                    "ENE", "FEB", "MAR", "ABR",
                    "MAY", "JUN", "JUL", "AGO",
                    "SEP", "OCT", "NOV", "DIC"
                ],
                1
            )
        }

        for celda in row.tolist():

            match = re.fullmatch(
                r"\s*(\d{2})/([A-Z]{3})/(\d{2})"
                r"\s*-\s*(\d{2})(\d{2})\s*",
                str(celda).upper()
            )

            if match:

                dia, mes, anio, hora, minuto = (
                    match.groups()
                )

                fechas.append(
                    datetime(
                        2000 + int(anio),
                        meses[mes],
                        int(dia),
                        int(hora),
                        int(minuto),
                        tzinfo=timezone(
                            timedelta(hours=-3)
                        )
                    ).isoformat()
                )

        resultado["thresholds_verified"] = (
            alerta is not None
            and evacuacion is not None
        )

        resultado.update(
            _metadatos_rio({

                "observed_at": (
                    fechas[0] if fechas else None
                ),

                "reference": (
                    "Referencia propia del hidrómetro PNA "
                    "Buenos Aires (cero no equiparado a PUR)"
                ),

                "source_name": "Prefectura Naval Argentina",
                "source_url": PREFECTURA_URL,

                "fetched_at": (
                    datetime.now(timezone.utc).isoformat()
                ),

                "unit": "m",
            })
        )

        return resultado

    except Exception as e:

        return {
            "nivel_rio_m": None,
            "river_source": "none",
            "river_site_name": None,
            "alerta_rio_m": DEFAULT_ALERTA_M,
            "evacuacion_rio_m": DEFAULT_EVACUACION_M,
            "thresholds_source": (
                "thresholds_default_buenos_aires"
            ),
            "river_errors": [
                "Prefectura directa: " + str(e)
            ],
            **_metadatos_rio({}),
        }


# =========================================================
# VALIDACIÓN DE UMBRALES
# Sin cambios respecto de la versión anterior.
# =========================================================


def _validar_umbrales(resultado):

    validos = (

        resultado.get("river_source") == "prefectura_direct"

        and resultado.get("river_site_name")
        == "Buenos Aires / De la Plata"

        and resultado.get("river_reference")
        == (
            "Referencia propia del hidrómetro PNA "
            "Buenos Aires (cero no equiparado a PUR)"
        )

        and resultado.get("thresholds_verified") is True

        and resultado.get("river_unit") == "m"

        and _to_float(
            resultado.get("alerta_rio_m")
        ) is not None

        and _to_float(
            resultado.get("evacuacion_rio_m")
        ) is not None

        and 0 < _to_float(
            resultado["alerta_rio_m"]
        ) < _to_float(
            resultado["evacuacion_rio_m"]
        )
    )

    resultado["thresholds_verified"] = validos

    if not validos:

        resultado["alerta_rio_m"] = None
        resultado["evacuacion_rio_m"] = None
        resultado["thresholds_source"] = None

    return resultado


def fetch_river_shn_direct():

    from app.services.shn import fetch_hidro

    payload = fetch_hidro()

    if not payload:
        raise ValueError(
            "SHN: no se obtuvo una medición verificable"
        )

    resultado = {

        "nivel_rio_m": _to_float(
            payload.get("value_m")
        ),

        "river_previous_value_m": _to_float(
            payload.get("previous_value_m")
        ),

        "river_variacion_m": _to_float(
            payload.get("variacion_m")
        ),

        "river_tendencia": payload.get("tendencia"),

        "river_source": "hidro_html",

        "river_site_name": payload.get("station"),

        "river_errors": [],
    }

    resultado.update(
        _metadatos_rio(payload)
    )

    return _validar_umbrales(resultado)


# =========================================================
# HG-001
# SHN COMO FUENTE PRINCIPAL
# CONSERVACIÓN DEL ÚLTIMO DATO VÁLIDO
# =========================================================


def fetch_river():

    """
    HG-001:

    Nunca borrar el último dato válido.
    Nunca sustituir un dato faltante por cero.
    Nunca modificar su fecha original.
    Nunca presentar un dato histórico como actual.

    Consultar SHN y respaldo GitHub en paralelo.
    Conservar la medición válida más reciente.
    """

    from concurrent.futures import ThreadPoolExecutor

    from app.services.shn import fetch_hidro

    from app.services.river_cache import (
        latest_shn,
        validate_shn
    )

    def remote():

        url = os.getenv(
            "PREFECTURA_CACHE_URL",
            CACHE_URL_DEFAULT
        )

        sep = "&" if "?" in url else "?"

        response = requests.get(
            url + sep + "t=" + str(int(time.time())),
            timeout=8,
            headers={
                "User-Agent": "HydroGuard"
            }
        )

        response.raise_for_status()

        return response.json()

    candidates = []
    errors = []

    # Consultas simultáneas para reducir la demora.

    with ThreadPoolExecutor(max_workers=2) as pool:

        jobs = [
            (name, pool.submit(func))
            for name, func in (
                ("directo", fetch_hidro),
                ("github", remote)
            )
        ]

        for name, job in jobs:

            try:

                value = validate_shn(
                    job.result()
                )

                if value is None:

                    raise ValueError(
                        "medición SHN no verificable"
                    )

                candidates.append(
                    (name, value)
                )

            except Exception as exc:

                errors.append(
                    name + ": " + str(exc)
                )

    # Seleccionar el último dato válido entre:
    # - SHN directo
    # - GitHub
    # - Caché SQLite
    # - Memoria
    # - Semilla inicial

    payload, origin, storage_error = (
        latest_shn(candidates)
    )

    if storage_error:
        errors.append(storage_error)

    if payload is None:

        # Protección excepcional si no existe
        # ninguna medición verificable.

        return {
            "nivel_rio_m": None,
            "thresholds_verified": False,
            "river_source": "none",
            "river_errors": errors,
        }

    result = {

        "nivel_rio_m": payload["value_m"],

        "river_previous_value_m": (
            payload.get("previous_value_m")
        ),

        "river_variacion_m": (
            payload.get("variacion_m")
        ),

        "river_tendencia": (
            payload.get("tendencia")
        ),

        "river_source": "hidro_html",

        "river_site_name": payload["station"],

        "river_is_cached": (
            origin != "directo"
        ),

        "river_selection": (
            "SHN directo"
            if origin == "directo"
            else "Último dato válido SHN (" + origin + ")"
        ),

        "river_fallback_errors": errors,

        "river_errors": [],
    }

    result.update(
        _metadatos_rio(payload)
    )

    return _validar_umbrales(result)
