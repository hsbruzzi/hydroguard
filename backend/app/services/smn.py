
"""
HydroGuard - Servicio de alertas SMN.

HG-011 - Version candidata v0.1.2.

Clasificacion geografica y temporal.
Agrupacion de avisos equivalentes.
Conservacion de fuentes oficiales.
"""

import copy
import math
import threading
import time
import urllib.request
import xml.etree.ElementTree as ET

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse


# =========================================================
# CONFIGURACION
# =========================================================

FEEDS = {
    "alertas": "https://ssl.smn.gob.ar/CAP/AR.php",
    "acp": (
        "https://ssl.smn.gob.ar/feeds/CAP/"
        "avisocortoplazo/rss_acpCAP.xml"
    ),
}

NS = {
    "c": "urn:oasis:names:tc:emergency:cap:1.2",
}

# Punto operativo de referencia HydroGuard.

LOCAL_LAT = -34.684
LOCAL_LON = -58.342

# Region complementaria.
# Sur, oeste, norte, este.

REGION = (
    -35.10,
    -58.60,
    -34.55,
    -58.10
)

TTL_SECONDS = 300
MAX_FEED_AGE_SECONDS = 7200

_LOCK = threading.Lock()

_CACHE = None
_CACHE_TIME = 0.0


# =========================================================
# FUNCIONES AUXILIARES
# =========================================================


def _date(value):

    if not value:

        raise ValueError(
            "Fecha ausente"
        )

    try:

        result = datetime.fromisoformat(
            value.strip().replace("Z", "+00:00")
        )

    except ValueError:

        result = parsedate_to_datetime(
            value
        )

    if (
        result.tzinfo is None
        or result.utcoffset() is None
    ):

        raise ValueError(
            "Fecha sin zona horaria"
        )

    return result


def _normalize(value):

    return " ".join(
        str(value or "").casefold().split()
    )


def _xml(url):

    parsed = urlparse(url)

    if (
        parsed.scheme != "https"
        or parsed.hostname != "ssl.smn.gob.ar"
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
    ):

        raise ValueError(
            "Enlace CAP fuera del origen oficial esperado"
        )

    request = urllib.request.Request(

        url,

        headers={
            "User-Agent": "HydroGuard/1.0",
        }
    )

    with urllib.request.urlopen(

        request,

        timeout=12

    ) as response:

        final = urlparse(
            response.geturl()
        )

        if (
            final.scheme != "https"
            or final.hostname != "ssl.smn.gob.ar"
            or final.username
            or final.password
            or final.port not in (None, 443)
        ):

            raise ValueError(
                "Redireccion fuera del origen oficial"
            )

        raw = response.read(
            2_000_001
        )

    if (
        len(raw) > 2_000_000
        or b"<!DOCTYPE" in raw.upper()
    ):

        raise ValueError(
            "Documento XML no admitido"
        )

    return ET.fromstring(raw)


# =========================================================
# HG-011 - ANALISIS GEOGRAFICO
# =========================================================


def _parse_polygon(value):

    points = []

    for pair in (value or "").split():

        lat, lon = map(
            float,
            pair.split(",")
        )

        if not (

            math.isfinite(lat)

            and math.isfinite(lon)

            and -90 <= lat <= 90

            and -180 <= lon <= 180
        ):

            raise ValueError(
                "Coordenada CAP invalida"
            )

        points.append(
            (lat, lon)
        )

    if (

        len(points) < 4

        or points[0] != points[-1]

        or len(set(points)) < 3

    ):

        raise ValueError(
            "Poligono CAP incompleto"
        )

    return points


def _point_on_segment(lat, lon, a, b):

    ay, ax = a
    by, bx = b

    dx = bx - ax
    dy = by - ay

    length = math.hypot(dx, dy)

    if length == 0:

        return math.hypot(
            lon - ax,
            lat - ay
        ) <= 1e-9

    cross = (
        (lon - ax) * dy
        - (lat - ay) * dx
    )

    if abs(cross) / length > 1e-9:

        return False

    return (

        min(ax, bx) - 1e-9
        <= lon
        <= max(ax, bx) + 1e-9

        and

        min(ay, by) - 1e-9
        <= lat
        <= max(ay, by) + 1e-9
    )


def _point_in_polygon(lat, lon, points):

    """
    Algoritmo Ray Casting.

    Un punto situado sobre el borde del
    poligono se considera incluido.
    """

    inside = False

    for a, b in zip(
        points,
        points[1:]
    ):

        if _point_on_segment(
            lat, lon, a, b
        ):

            return True

        ay, ax = a
        by, bx = b

        if (ay > lat) != (by > lat):

            intersection = (

                ax +

                (lat - ay) *

                (bx - ax) /

                (by - ay)
            )

            if lon < intersection:

                inside = not inside

    return inside


def _regional_polygon(points):

    south, west, north, east = REGION

    return (

        min(p[0] for p in points) <= north

        and max(p[0] for p in points) >= south

        and min(p[1] for p in points) <= east

        and max(p[1] for p in points) >= west
    )


def _area_scope(area):

    """
    Clasificacion geografica:

    local:
        El punto operativo esta dentro
        de un poligono CAP.

    regional:
        Existe coincidencia con la
        envolvente regional.

    fuera:
        No existe coincidencia.

    indeterminada:
        No se pudo verificar la cobertura.
    """

    name = area.findtext(
        "c:areaDesc",
        default="",
        namespaces=NS
    ).strip()

    if not name:

        name = "Area sin descripcion"

    polygons = area.findall(
        "c:polygon",
        NS
    )

    circles = area.findall(
        "c:circle",
        NS
    )

    local = False
    regional = False
    unknown = bool(circles)

    if not polygons:

        unknown = True

    for polygon in polygons:

        try:

            points = _parse_polygon(
                polygon.text
            )

        except (TypeError, ValueError):

            unknown = True

            continue

        if _point_in_polygon(

            LOCAL_LAT,

            LOCAL_LON,

            points
        ):

            local = True

        if _regional_polygon(points):

            regional = True

    if local:

        scope = "local"

    elif unknown:

        scope = "indeterminada"

    elif regional:

        scope = "regional"

    else:

        scope = "fuera"

    return {

        "nombre": name,

        "alcance": scope,

        "cobertura_incompleta": unknown
    }


# =========================================================
# LECTURA DE DOCUMENTOS CAP
# =========================================================


def _cap(url):

    root = _xml(url)

    if root.tag != "{" + NS["c"] + "}alert":

        raise ValueError(
            "Documento no es CAP 1.2"
        )

    def field(name):

        return root.findtext(

            "c:" + name,

            default="",

            namespaces=NS
        )

    identifier = field("identifier")
    sender = field("sender")

    if not identifier or not sender:

        raise ValueError(
            "CAP sin identificador o emisor"
        )

    sent = _date(
        field("sent")
    )

    return (

        root,

        identifier,

        sender,

        sent,

        field("status"),

        field("msgType"),

        field("references"),
    )


# =========================================================
# HG-011 - AGRUPACION DE ALERTAS
# =========================================================


def _group_records(records):

    """
    Agrupar avisos equivalentes para
    evitar repeticiones visuales.

    No agrupar diferentes severidades,
    horarios, descripciones o instrucciones.
    Conservar las areas, fuentes e IDs.
    """

    grouped = {}

    for record in records:

        key = (

            record["tipo"],

            _normalize(record["evento"]),

            record["severidad_cap"],

            record["alcance"],

            record["periodo"],

            _date(record["emitido_at"]),

            _date(record["efectivo_at"]),

            _date(record["inicio_at"]),

            _date(record["vence_at"]),

            _normalize(
                record["descripcion"]
            ),

            _normalize(
                record["instrucciones"]
            ),
        )

        if key not in grouped:

            grouped[key] = copy.deepcopy(
                record
            )

            grouped[key]["ids"] = [
                record["id"]
            ]

            grouped[key]["urls"] = [
                record["url"]
            ]

            grouped[key]["avisos_agrupados"] = 1

            continue

        current = grouped[key]

        current["avisos_agrupados"] += 1

        if record["id"] not in current["ids"]:

            current["ids"].append(
                record["id"]
            )

        if record["url"] not in current["urls"]:

            current["urls"].append(
                record["url"]
            )

        for area in record["areas"]:

            if area not in current["areas"]:

                current["areas"].append(
                    area
                )

    severity_order = {

        "Extreme": 0,

        "Severe": 1,

        "Moderate": 2,

        "Minor": 3
    }

    scope_order = {

        "local": 0,

        "indeterminada": 1,

        "regional": 2
    }

    return sorted(

        grouped.values(),

        key=lambda a: (

            scope_order.get(
                a["alcance"], 9
            ),

            a["periodo"] != "en vigencia",

            severity_order.get(
                a["severidad_cap"], 9
            ),

            _date(a["inicio_at"])
        )
    )


# =========================================================
# ADQUISICION DE ALERTAS
# =========================================================


def _collect(now):

    errors = []
    records = []
    feeds = []
    links = {}

    for kind, url in FEEDS.items():

        try:

            channel = _xml(url).find(
                "channel"
            )

            if channel is None:

                raise ValueError(
                    "RSS sin canal"
                )

            built = _date(
                channel.findtext(
                    "lastBuildDate"
                )
            )

            age = (
                now - built
            ).total_seconds()

            if not (

                -300 <= age
                <= MAX_FEED_AGE_SECONDS

            ):

                raise ValueError(
                    "RSS atrasado o con fecha futura"
                )

            items = channel.findall(
                "item"
            )

            if not items:

                raise ValueError(
                    "RSS vacio sin confirmacion explicita"
                )

            for item in items:

                description = _normalize(
                    item.findtext(
                        "description"
                    )
                )

                if (

                    kind == "acp"

                    and "no se han emitido avisos"
                    in description

                ):

                    continue

                link = item.findtext(
                    "link"
                )

                if not link:

                    raise ValueError(
                        "Item RSS sin enlace CAP"
                    )

                # Un documento publicado en ambos
                # canales se consulta una sola vez.

                links.setdefault(
                    link,
                    set()
                ).add(kind)

            feeds.append({

                "tipo": kind,

                "url": url,

                "publicado_at": (
                    built.isoformat()
                ),
            })

        except Exception as error:

            errors.append(
                kind + ": " + str(error)
            )

    documents = []

    with ThreadPoolExecutor(

        max_workers=4

    ) as pool:

        jobs = [

            (
                url,
                pool.submit(_cap, url)
            )

            for url in links
        ]

        for url, job in jobs:

            try:

                documents.append(
                    (url, job.result())
                )

            except Exception as error:

                errors.append(
                    url + ": " + str(error)
                )

    # -----------------------------------------------------
    # CANCELACIONES Y ACTUALIZACIONES CAP
    # -----------------------------------------------------

    superseded = set()

    for _, document in documents:

        (
            root,
            identifier,
            sender,
            sent,
            status,
            message,
            references,
        ) = document

        if (

            status == "Actual"

            and sent <= now

            and message in {
                "Update",
                "Cancel"
            }

        ):

            for reference in references.split():

                parts = reference.split(",")

                if len(parts) == 3:

                    try:

                        superseded.add((

                            parts[0],

                            parts[1],

                            _date(parts[2])
                        ))

                    except (TypeError, ValueError):

                        errors.append(
                            "Referencia CAP invalida: "
                            + identifier
                        )

                else:

                    errors.append(
                        "Referencia CAP incompleta: "
                        + identifier
                    )

    # -----------------------------------------------------
    # PROCESAMIENTO DE AVISOS
    # -----------------------------------------------------

    for url, document in documents:

        (
            root,
            identifier,
            sender,
            sent,
            status,
            message,
            references,
        ) = document

        if (

            status != "Actual"

            or (
                sender,
                identifier,
                sent
            ) in superseded

            or message == "Cancel"

        ):

            continue

        if (

            message not in {
                "Alert",
                "Update"
            }

            or sent > now

        ):

            errors.append(
                identifier
                + ": tipo o emision CAP no evaluable"
            )

            continue

        infos = root.findall(
            "c:info",
            NS
        )

        if not infos:

            errors.append(
                identifier
                + ": CAP sin informacion"
            )

            continue

        for info in infos:

            try:

                def field(name):

                    return info.findtext(

                        "c:" + name,

                        default="",

                        namespaces=NS
                    )

                expires = _date(
                    field("expires")
                )

                if expires <= now:

                    continue

                effective = _date(

                    field("effective")

                    or sent.isoformat()
                )

                onset = _date(

                    field("onset")

                    or effective.isoformat()
                )

                if (

                    effective >= expires

                    or onset >= expires

                ):

                    raise ValueError(
                        "Fechas CAP incompatibles"
                    )

                areas = info.findall(
                    "c:area",
                    NS
                )

                if not areas:

                    raise ValueError(
                        "CAP vigente sin areas"
                    )

                classified = [

                    _area_scope(area)

                    for area in areas
                ]

                if any(

                    a["cobertura_incompleta"]

                    for a in classified

                ):

                    errors.append(

                        identifier

                        + ": cobertura CAP incompleta"
                    )

                relevant = [

                    a for a in classified

                    if a["alcance"] != "fuera"
                ]

                if not relevant:

                    continue

                severity = field(
                    "severity"
                )

                if severity not in {

                    "Minor",

                    "Moderate",

                    "Severe",

                    "Extreme",

                }:

                    raise ValueError(
                        "Severidad CAP no evaluable"
                    )

                period = (

                    "previsto"

                    if max(
                        onset,
                        effective
                    ) > now

                    else "en vigencia"
                )

                # Un mismo aviso puede contener
                # areas locales y regionales.

                for scope in (

                    "local",

                    "regional",

                    "indeterminada"
                ):

                    matching_areas = [

                        a for a in relevant

                        if a["alcance"] == scope
                    ]

                    if not matching_areas:

                        continue

                    records.append({

                        "id": identifier,

                        "tipo": (
                            "acp"
                            if "acp" in links[url]
                            else "alertas"
                        ),

                        "canales": sorted(
                            links[url]
                        ),

                        "evento": field("event"),

                        "severidad_cap": severity,

                        "color_oficial": None,

                        "alcance": scope,

                        "areas": matching_areas,

                        "emitido_at": (
                            sent.isoformat()
                        ),

                        "efectivo_at": (
                            effective.isoformat()
                        ),

                        "inicio_at": (
                            onset.isoformat()
                        ),

                        "vence_at": (
                            expires.isoformat()
                        ),

                        "periodo": period,

                        "descripcion": (
                            field("description")
                        ),

                        "instrucciones": (
                            field("instruction")
                        ),

                        "url": url,
                    })

            except Exception as error:

                errors.append(

                    identifier

                    + ": "

                    + str(error)
                )

    # -----------------------------------------------------
    # AGRUPACION Y CLASIFICACION FINAL
    # -----------------------------------------------------

    grouped = _group_records(
        records
    )

    local_current = [

        a for a in grouped

        if a["alcance"] == "local"

        and a["periodo"] == "en vigencia"
    ]

    local_future = [

        a for a in grouped

        if a["alcance"] == "local"

        and a["periodo"] == "previsto"
    ]

    regional = [

        a for a in grouped

        if a["alcance"] == "regional"
    ]

    unknown = [

        a for a in grouped

        if a["alcance"] == "indeterminada"
    ]

    return {

        "verificado": (

            not errors

            and len(feeds) == len(FEEDS)
        ),

        "consultado_at": now.isoformat(),

        # Compatibilidad con la API anterior.

        "avisos": grouped,

        # Clasificacion HG-011.

        "avisos_locales_vigentes": local_current,

        "avisos_locales_previstos": local_future,

        "avisos_regionales": regional,

        "avisos_indeterminados": unknown,

        "cantidad_registros_originales": (
            len(records)
        ),

        "cantidad_avisos_agrupados": (
            len(grouped)
        ),

        "fuentes": feeds,

        "errores": errors,

        "cobertura": (

            "Cobertura local por punto dentro "

            "del poligono CAP. "

            "Cobertura regional aproximada "

            "por envolventes."
        ),

        "punto_local": {

            "latitud": LOCAL_LAT,

            "longitud": LOCAL_LON,
        },

        "region_sur_oeste_norte_este": (
            list(REGION)
        ),

        "max_antiguedad_rss_segundos": (
            MAX_FEED_AGE_SECONDS
        ),
    }


# =========================================================
# CACHE SMN
# =========================================================


def fetch_smn():

    """
    Devuelve alertas clasificadas y
    errores de disponibilidad.

    Nunca interpreta una falla como
    ausencia de alertas.
    """

    global _CACHE, _CACHE_TIME

    with _LOCK:

        if (

            _CACHE is not None

            and time.monotonic() - _CACHE_TIME

            < TTL_SECONDS

        ):

            return copy.deepcopy(
                _CACHE
            )

        result = _collect(
            datetime.now(timezone.utc)
        )

        _CACHE = result

        _CACHE_TIME = time.monotonic()

        return copy.deepcopy(result)
