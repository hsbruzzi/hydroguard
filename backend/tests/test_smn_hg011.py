
"""
HydroGuard - Pruebas automatizadas HG-011.

Version candidata v0.1.2.

Validacion de:
- Cobertura geografica.
- Agrupacion de alertas.
- Vigencia temporal.
- Cancelaciones CAP.
- Evaluacion del semaforo.
- Disponibilidad de fuentes.

Todos los datos utilizados son simulados.
No requiere conexiones externas.
"""

import unittest
import xml.etree.ElementTree as ET

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.services import smn

from app.engine.semaforo import (
    evaluar_smn,
    calcular_semaforo,
    build_estado,
)


# =========================================================
# CONFIGURACION DE DATOS SIMULADOS
# =========================================================

NS = smn.NS["c"]

SENDER = "test@smn.gob.ar"

URL_A = "https://ssl.smn.gob.ar/test-a.xml"
URL_B = "https://ssl.smn.gob.ar/test-b.xml"
URL_C = "https://ssl.smn.gob.ar/test-c.xml"

LAT = smn.LOCAL_LAT
LON = smn.LOCAL_LON


def polygon_text(points):

    return " ".join(
        f"{lat},{lon}"
        for lat, lon in points
    )


LOCAL_POLYGON = polygon_text([

    (LAT - 0.02, LON - 0.02),
    (LAT - 0.02, LON + 0.02),
    (LAT + 0.02, LON + 0.02),
    (LAT + 0.02, LON - 0.02),
    (LAT - 0.02, LON - 0.02),
])


REGIONAL_POLYGON = polygon_text([

    (-34.95, -58.50),
    (-34.95, -58.45),
    (-34.90, -58.45),
    (-34.90, -58.50),
    (-34.95, -58.50),
])


OUTSIDE_POLYGON = polygon_text([

    (-31.00, -64.00),
    (-31.00, -63.90),
    (-30.90, -63.90),
    (-30.90, -64.00),
    (-31.00, -64.00),
])


def element(parent, name, value=None):

    node = ET.SubElement(
        parent,
        "{" + NS + "}" + name
    )

    if value is not None:
        node.text = str(value)

    return node


def make_area(name, polygon=None):

    area = ET.Element(
        "{" + NS + "}area"
    )

    element(area, "areaDesc", name)

    if polygon is not None:

        element(
            area,
            "polygon",
            polygon
        )

    return area


def make_notice(now, **changes):

    notice = {

        "id": "test-001",

        "tipo": "alertas",

        "evento": "Viento",

        "severidad_cap": "Moderate",

        "color_oficial": None,

        "alcance": "local",

        "periodo": "en vigencia",

        "emitido_at": (
            now - timedelta(hours=2)
        ).isoformat(),

        "efectivo_at": (
            now - timedelta(hours=1)
        ).isoformat(),

        "inicio_at": (
            now - timedelta(minutes=30)
        ).isoformat(),

        "vence_at": (
            now + timedelta(hours=3)
        ).isoformat(),

        "descripcion": (
            "Vientos de 30 a 45 km/h."
        ),

        "instrucciones": (
            "Consultar indicaciones oficiales."
        ),

        "areas": [
            {
                "nombre": "Zona simulada A",
                "alcance": "local",
                "cobertura_incompleta": False,
            }
        ],

        "url": URL_A,
    }

    notice.update(changes)

    return notice


def make_result(now, notices=None, **changes):

    result = {

        "verificado": True,

        "consultado_at": now.isoformat(),

        "avisos": notices or [],

        "errores": [],

        "fuentes": [
            {
                "tipo": "alertas",
                "url": smn.FEEDS["alertas"],
                "publicado_at": now.isoformat(),
            },
            {
                "tipo": "acp",
                "url": smn.FEEDS["acp"],
                "publicado_at": now.isoformat(),
            },
        ],
    }

    result.update(changes)

    return result


# =========================================================
# SIMULACION DE DOCUMENTOS XML OFICIALES
# =========================================================


def make_rss(now, urls=None, no_acp=False):

    root = ET.Element("rss")

    channel = ET.SubElement(root, "channel")

    ET.SubElement(
        channel,
        "lastBuildDate"
    ).text = now.isoformat()

    if no_acp:

        item = ET.SubElement(channel, "item")

        ET.SubElement(
            item,
            "description"
        ).text = "No se han emitido avisos"

    for url in urls or []:

        item = ET.SubElement(channel, "item")

        ET.SubElement(item, "link").text = url

        ET.SubElement(
            item,
            "description"
        ).text = "Aviso simulado"

    return root


def make_cap(
    now,
    identifier,
    polygon=LOCAL_POLYGON,
    area_name="Zona simulada A",
    message="Alert",
    references="",
    sent=None,
):

    sent = sent or (
        now - timedelta(hours=2)
    )

    root = ET.Element(
        "{" + NS + "}alert"
    )

    element(root, "identifier", identifier)
    element(root, "sender", SENDER)
    element(root, "sent", sent.isoformat())
    element(root, "status", "Actual")
    element(root, "msgType", message)
    element(root, "references", references)

    if message == "Cancel":
        return root

    info = element(root, "info")

    element(info, "event", "Viento")
    element(info, "severity", "Moderate")

    element(
        info,
        "effective",
        (now - timedelta(hours=1)).isoformat()
    )

    element(
        info,
        "onset",
        (now - timedelta(minutes=30)).isoformat()
    )

    element(
        info,
        "expires",
        (now + timedelta(hours=3)).isoformat()
    )

    element(
        info,
        "description",
        "Vientos de 30 a 45 km/h."
    )

    element(
        info,
        "instruction",
        "Consultar indicaciones oficiales."
    )

    info.append(
        make_area(area_name, polygon)
    )

    return root


# =========================================================
# GRUPO 1 - COBERTURA GEOGRAFICA
# =========================================================


class GeographyHG011Tests(unittest.TestCase):

    def test_01_local_polygon(self):

        area = make_area(
            "Zona local simulada",
            LOCAL_POLYGON
        )

        result = smn._area_scope(area)

        self.assertEqual(
            result["alcance"],
            "local"
        )

        self.assertFalse(
            result["cobertura_incompleta"]
        )


    def test_02_regional_polygon(self):

        area = make_area(
            "Zona regional simulada",
            REGIONAL_POLYGON
        )

        result = smn._area_scope(area)

        self.assertEqual(
            result["alcance"],
            "regional"
        )


    def test_03_outside_region(self):

        area = make_area(
            "Zona distante simulada",
            OUTSIDE_POLYGON
        )

        result = smn._area_scope(area)

        self.assertEqual(
            result["alcance"],
            "fuera"
        )


    def test_04_bounding_box_false_positive(self):

        # El punto local coincide con la envolvente,
        # pero esta fuera del poligono triangular.

        triangle = polygon_text([

            (LAT - 0.03, LON - 0.03),
            (LAT - 0.03, LON + 0.01),
            (LAT + 0.01, LON - 0.03),
            (LAT - 0.03, LON - 0.03),
        ])

        result = smn._area_scope(
            make_area("Triangulo", triangle)
        )

        self.assertEqual(
            result["alcance"],
            "regional"
        )


    def test_05_point_on_boundary(self):

        points = [

            (LAT, LON - 0.02),
            (LAT, LON + 0.02),
            (LAT + 0.02, LON + 0.02),
            (LAT + 0.02, LON - 0.02),
            (LAT, LON - 0.02),
        ]

        self.assertTrue(
            smn._point_in_polygon(
                LAT,
                LON,
                points
            )
        )


    def test_06_missing_polygon(self):

        result = smn._area_scope(
            make_area("Sin geometria")
        )

        self.assertEqual(
            result["alcance"],
            "indeterminada"
        )

        self.assertTrue(
            result["cobertura_incompleta"]
        )


    def test_07_invalid_polygon(self):

        area = make_area(
            "Poligono invalido",
            "nan,-58.30 -34.60,-58.30"
        )

        result = smn._area_scope(area)

        self.assertEqual(
            result["alcance"],
            "indeterminada"
        )

        self.assertTrue(
            result["cobertura_incompleta"]
        )


# =========================================================
# GRUPO 2 - AGRUPACION DE ALERTAS
# =========================================================


class GroupingHG011Tests(unittest.TestCase):

    def setUp(self):

        self.now = datetime.now(timezone.utc)


    def test_08_group_equivalent_alerts(self):

        a = make_notice(self.now)

        b = make_notice(
            self.now,
            id="test-002",
            url=URL_B,
            areas=[
                {
                    "nombre": "Zona simulada B",
                    "alcance": "local",
                    "cobertura_incompleta": False,
                }
            ]
        )

        grouped = smn._group_records([a, b])

        self.assertEqual(len(grouped), 1)

        result = grouped[0]

        self.assertEqual(
            result["avisos_agrupados"],
            2
        )

        self.assertEqual(
            set(result["ids"]),
            {"test-001", "test-002"}
        )

        self.assertEqual(
            set(result["urls"]),
            {URL_A, URL_B}
        )

        self.assertEqual(
            len(result["areas"]),
            2
        )

        # No modificar los registros originales.

        self.assertNotIn(
            "avisos_agrupados",
            a
        )


    def test_09_different_severity_not_grouped(self):

        a = make_notice(self.now)

        b = make_notice(
            self.now,
            id="test-002",
            severidad_cap="Severe"
        )

        self.assertEqual(
            len(smn._group_records([a, b])),
            2
        )


    def test_10_different_period_not_grouped(self):

        a = make_notice(self.now)

        b = make_notice(
            self.now,
            id="test-002",
            inicio_at=(
                self.now + timedelta(hours=1)
            ).isoformat(),
            periodo="previsto"
        )

        self.assertEqual(
            len(smn._group_records([a, b])),
            2
        )


    def test_11_local_and_regional_not_grouped(self):

        a = make_notice(self.now)

        b = make_notice(
            self.now,
            id="test-002",
            alcance="regional"
        )

        self.assertEqual(
            len(smn._group_records([a, b])),
            2
        )


    def test_12_different_instructions_not_grouped(self):

        a = make_notice(self.now)

        b = make_notice(
            self.now,
            id="test-002",
            instrucciones="Evitar desplazamientos."
        )

        self.assertEqual(
            len(smn._group_records([a, b])),
            2
        )


# =========================================================
# GRUPO 3 - ADQUISICION Y DOCUMENTOS CAP
# =========================================================


class CollectionHG011Tests(unittest.TestCase):

    def setUp(self):

        self.now = datetime.now(timezone.utc)


    def collect(self, documents):

        pages = {

            smn.FEEDS["alertas"]: make_rss(
                self.now,
                list(documents)
            ),

            smn.FEEDS["acp"]: make_rss(
                self.now,
                no_acp=True
            ),
        }

        pages.update(documents)

        with patch.object(
            smn,
            "_xml",
            side_effect=lambda url: pages[url]
        ):

            return smn._collect(self.now)


    def test_13_collect_and_group_xml_alerts(self):

        result = self.collect({

            URL_A: make_cap(
                self.now,
                "test-001",
                area_name="Zona A"
            ),

            URL_B: make_cap(
                self.now,
                "test-002",
                area_name="Zona B"
            ),
        })

        self.assertTrue(result["verificado"])

        self.assertEqual(
            result["cantidad_registros_originales"],
            2
        )

        self.assertEqual(
            result["cantidad_avisos_agrupados"],
            1
        )

        self.assertEqual(
            len(result["avisos_locales_vigentes"]),
            1
        )


    def test_14_cancelled_alert_removed(self):

        original_sent = (
            self.now - timedelta(hours=2)
        )

        references = (
            SENDER + ",test-001,"
            + original_sent.isoformat()
        )

        result = self.collect({

            URL_A: make_cap(
                self.now,
                "test-001",
                sent=original_sent
            ),

            URL_B: make_cap(
                self.now,
                "test-cancel",
                message="Cancel",
                references=references,
                sent=(
                    self.now - timedelta(minutes=10)
                )
            ),
        })

        self.assertTrue(result["verificado"])

        self.assertEqual(
            result["avisos"],
            []
        )


    def test_15_updated_alert_replaces_original(self):

        original_sent = (
            self.now - timedelta(hours=2)
        )

        references = (
            SENDER + ",test-001,"
            + original_sent.isoformat()
        )

        result = self.collect({

            URL_A: make_cap(
                self.now,
                "test-001",
                sent=original_sent
            ),

            URL_B: make_cap(
                self.now,
                "test-update",
                message="Update",
                references=references,
                sent=(
                    self.now - timedelta(minutes=10)
                )
            ),
        })

        self.assertTrue(result["verificado"])

        self.assertEqual(
            len(result["avisos"]),
            1
        )

        self.assertEqual(
            result["avisos"][0]["id"],
            "test-update"
        )


    def test_16_unavailable_feeds(self):

        with patch.object(
            smn,
            "_xml",
            side_effect=TimeoutError(
                "Fuente no disponible"
            )
        ):

            result = smn._collect(self.now)

        self.assertFalse(
            result["verificado"]
        )

        self.assertTrue(
            result["errores"]
        )


    def test_17_unknown_geography_kept(self):

        result = self.collect({

            URL_A: make_cap(
                self.now,
                "test-001",
                polygon=None
            ),
        })

        self.assertFalse(
            result["verificado"]
        )

        self.assertEqual(
            len(result["avisos_indeterminados"]),
            1
        )

        self.assertEqual(
            result["avisos_locales_vigentes"],
            []
        )


# =========================================================
# GRUPO 4 - EVALUACION TEMPORAL Y SEMAFORO
# =========================================================


class EvaluationHG011Tests(unittest.TestCase):

    def setUp(self):

        self.now = datetime.now(timezone.utc)


    def evaluate(self, notices, **changes):

        return evaluar_smn(
            make_result(
                self.now,
                notices,
                **changes
            )
        )


    def test_18_current_local_moderate(self):

        color, ok, notices, errors = self.evaluate([
            make_notice(self.now)
        ])

        self.assertEqual(color, "amarillo")

        self.assertTrue(ok)

        self.assertTrue(
            notices[0]["afecta_semaforo"]
        )

        self.assertEqual(errors, [])


    def test_19_current_local_severe(self):

        color, ok, notices, errors = self.evaluate([

            make_notice(
                self.now,
                severidad_cap="Severe"
            )
        ])

        self.assertEqual(color, "rojo")

        self.assertTrue(ok)


    def test_20_future_local_severe(self):

        color, ok, notices, errors = self.evaluate([

            make_notice(

                self.now,

                severidad_cap="Severe",

                inicio_at=(
                    self.now + timedelta(hours=1)
                ).isoformat()
            )
        ])

        self.assertEqual(
            color,
            "sin avisos locales vigentes"
        )

        self.assertTrue(ok)

        self.assertEqual(
            notices[0]["periodo"],
            "previsto"
        )

        self.assertFalse(
            notices[0]["afecta_semaforo"]
        )


    def test_21_future_effective_date(self):

        color, ok, notices, errors = self.evaluate([

            make_notice(

                self.now,

                efectivo_at=(
                    self.now + timedelta(hours=1)
                ).isoformat()
            )
        ])

        self.assertTrue(ok)

        self.assertEqual(
            notices[0]["periodo"],
            "previsto"
        )

        self.assertFalse(
            notices[0]["afecta_semaforo"]
        )


    def test_22_regional_severe(self):

        color, ok, notices, errors = self.evaluate([

            make_notice(
                self.now,
                alcance="regional",
                severidad_cap="Severe"
            )
        ])

        self.assertEqual(
            color,
            "sin avisos locales vigentes"
        )

        self.assertTrue(ok)

        self.assertFalse(
            notices[0]["afecta_semaforo"]
        )


    def test_23_expired_alert(self):

        color, ok, notices, errors = self.evaluate([

            make_notice(

                self.now,

                vence_at=(
                    self.now - timedelta(minutes=1)
                ).isoformat()
            )
        ])

        self.assertTrue(ok)

        self.assertEqual(notices, [])


    def test_24_recalculate_cached_period(self):

        # Un aviso guardado como previsto ya esta vigente.

        color, ok, notices, errors = self.evaluate([

            make_notice(
                self.now,
                periodo="previsto"
            )
        ])

        self.assertEqual(color, "amarillo")

        self.assertEqual(
            notices[0]["periodo"],
            "en vigencia"
        )

        self.assertTrue(
            notices[0]["afecta_semaforo"]
        )


    def test_25_unknown_coverage(self):

        color, ok, notices, errors = self.evaluate([

            make_notice(
                self.now,
                alcance="indeterminada"
            )
        ])

        self.assertFalse(ok)

        self.assertEqual(
            color,
            "no verificada"
        )

        self.assertFalse(
            notices[0]["afecta_semaforo"]
        )

        self.assertTrue(errors)


    def test_26_stale_query(self):

        color, ok, notices, errors = self.evaluate(

            [],

            consultado_at=(
                self.now - timedelta(hours=1)
            ).isoformat()
        )

        self.assertFalse(ok)

        self.assertEqual(
            color,
            "no verificada"
        )


    def test_27_missing_feed(self):

        color, ok, notices, errors = self.evaluate(

            [],

            fuentes=[
                {
                    "tipo": "alertas",
                    "publicado_at": self.now.isoformat()
                }
            ]
        )

        self.assertFalse(ok)

        self.assertEqual(
            color,
            "no verificada"
        )


    def test_28_local_alert_with_partial_failure(self):

        color, ok, notices, errors = self.evaluate(

            [make_notice(self.now)],

            verificado=False,

            errores=["Canal ACP no disponible"]
        )

        self.assertFalse(ok)

        self.assertEqual(
            color,
            "amarillo"
        )

        self.assertTrue(
            notices[0]["afecta_semaforo"]
        )


# =========================================================
# GRUPO 5 - INTEGRACION CON EL MOTOR
# =========================================================


class IntegrationHG011Tests(unittest.TestCase):

    def setUp(self):

        self.now = datetime.now(timezone.utc)


    def simulated_data(self, color, smn_ok):

        return {

            "nivel_rio_m": 0.36,

            "river_age_minutes": 1500,

            "weather_age_minutes": 10,

            "lluvia_actual_mm": 0,

            "lluvia_24h_mm": 0,

            "intensidad_mm_h": 0,

            "lluvia_3dias_mm": 0,

            "viento_kmh": 10,

            "direccion_viento": "S",

            "thresholds_verified": False,

            "alerta_smn": color,

            "smn_verificado": smn_ok,

            "datos_faltantes": [],
        }


    def test_29_no_false_yellow_or_green(self):

        data = self.simulated_data(
            "sin avisos locales vigentes",
            True
        )

        self.assertEqual(

            calcular_semaforo(data),

            "INFORMACIÓN INSUFICIENTE"
        )


    def test_30_local_warning_with_old_river(self):

        data = self.simulated_data(
            "amarillo",
            True
        )

        self.assertEqual(

            calcular_semaforo(data),

            "AMARILLO"
        )


    def test_31_rain_can_trigger_red_independently(self):

        data = self.simulated_data(
            "sin avisos locales vigentes",
            True
        )

        data["lluvia_24h_mm"] = 90

        self.assertEqual(

            calcular_semaforo(data),

            "ROJO"
        )


    def test_32_api_categories(self):

        notices = [

            make_notice(
                self.now,
                id="local-vigente"
            ),

            make_notice(

                self.now,

                id="local-previsto",

                inicio_at=(
                    self.now + timedelta(hours=1)
                ).isoformat()
            ),

            make_notice(
                self.now,
                id="regional",
                alcance="regional"
            ),
        ]

        with patch(
            "app.engine.semaforo.fetch_weather",
            return_value={}
        ), patch(
            "app.engine.semaforo.fetch_river",
            return_value={}
        ), patch(
            "app.engine.semaforo.fetch_smn",
            return_value=make_result(
                self.now,
                notices
            )
        ):

            result = build_estado()

        data = result["datos"]

        self.assertEqual(
            result["semaforo"],
            "AMARILLO"
        )

        self.assertEqual(
            len(data["smn_locales_vigentes"]),
            1
        )

        self.assertEqual(
            len(data["smn_locales_previstos"]),
            1
        )

        self.assertEqual(
            len(data["smn_regionales"]),
            1
        )

        self.assertEqual(
            data["smn_indeterminados"],
            []
        )

        self.assertEqual(
            data["smn_cantidad_agrupada"],
            3
        )


if __name__ == "__main__":

    unittest.main()
