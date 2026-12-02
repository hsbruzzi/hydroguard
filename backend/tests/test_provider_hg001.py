
"""
HydroGuard - Pruebas de integración HG-001
SHN, caché y motor del semáforo.
"""

import tempfile
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch, Mock

from app.services import river_cache as rc
from app.services.providers import fetch_river
from app.engine.semaforo import (
    build_estado,
    calcular_semaforo
)


# =========================================================
# GENERADOR DE DATOS SIMULADOS
# Exclusivamente para pruebas.
# =========================================================


def sample(minutes=10, level=0.36, **changes):

    result = {

        "source": "hidro_html",

        "source_name": "Servicio de Hidrografía Naval",

        "station": "Buenos Aires",

        "reference": rc.REFERENCE,

        "unit": "m",

        "value_m": level,

        "observed_at": (
            datetime.now(timezone.utc)
            - timedelta(minutes=minutes)
        ).isoformat(),
    }

    result.update(changes)

    return result


def remote_response(payload):

    response = Mock()

    response.json.return_value = payload

    return response


# =========================================================
# PRUEBAS DE INTEGRACIÓN DEL PROVEEDOR
# =========================================================


class ProviderHG001Tests(unittest.TestCase):

    def setUp(self):

        self.tmp = tempfile.TemporaryDirectory()

        self.db = str(
            Path(self.tmp.name)
            / "test.sqlite3"
        )

        self.env = patch.dict(
            "os.environ",
            {"HYDROGUARD_RIVER_DB": self.db}
        )

        self.env.start()

        self.seed = patch.object(
            rc,
            "SEED",
            Path(self.tmp.name) / "absent.json"
        )

        self.seed.start()

        rc._MEMORY.clear()


    def tearDown(self):

        self.seed.stop()
        self.env.stop()

        rc._MEMORY.clear()

        self.tmp.cleanup()


    # -----------------------------------------------------
    # TEST 01
    # SHN disponible.
    # -----------------------------------------------------

    def test_shn_available(self):

        a = sample()

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=a
        ), patch(
            "app.services.providers.requests.get",
            side_effect=TimeoutError("GitHub no disponible")
        ):

            result = fetch_river()

        self.assertEqual(
            result["nivel_rio_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["river_observed_at"],
            a["observed_at"]
        )

        self.assertFalse(
            result["river_is_cached"]
        )


    # -----------------------------------------------------
    # TEST 02
    # SHN no disponible; GitHub disponible.
    # -----------------------------------------------------

    def test_github_fallback(self):

        a = sample(200)

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=None
        ), patch(
            "app.services.providers.requests.get",
            return_value=remote_response(a)
        ):

            result = fetch_river()

        self.assertEqual(
            result["nivel_rio_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["river_observed_at"],
            a["observed_at"]
        )

        self.assertTrue(
            result["river_is_cached"]
        )


    # -----------------------------------------------------
    # TEST 03
    # SHN y GitHub no disponibles.
    # -----------------------------------------------------

    def test_total_provider_outage(self):

        a = sample(200)

        rc.latest_shn(
            [("directo", a)],
            self.db
        )

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=None
        ), patch(
            "app.services.providers.requests.get",
            side_effect=TimeoutError("Sin conexion")
        ):

            result = fetch_river()

        self.assertEqual(
            result["nivel_rio_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["river_observed_at"],
            a["observed_at"]
        )

        self.assertTrue(
            result["river_is_cached"]
        )


    # -----------------------------------------------------
    # TEST 04
    # SHN devuelve una medición anterior.
    # -----------------------------------------------------

    def test_shn_older_than_cache(self):

        a = sample(10, 0.45)

        b = sample(50, 0.30)

        rc.latest_shn(
            [("directo", a)],
            self.db
        )

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=b
        ), patch(
            "app.services.providers.requests.get",
            side_effect=TimeoutError()
        ):

            result = fetch_river()

        self.assertEqual(
            result["nivel_rio_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["river_observed_at"],
            a["observed_at"]
        )

        self.assertTrue(
            result["river_is_cached"]
        )


    # -----------------------------------------------------
    # TEST 05
    # GitHub contiene una medición más reciente.
    # -----------------------------------------------------

    def test_github_newer_than_direct(self):

        a = sample(60, 0.30)

        b = sample(10, 0.45)

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=a
        ), patch(
            "app.services.providers.requests.get",
            return_value=remote_response(b)
        ):

            result = fetch_river()

        self.assertEqual(
            result["nivel_rio_m"],
            b["value_m"]
        )

        self.assertEqual(
            result["river_observed_at"],
            b["observed_at"]
        )

        self.assertTrue(
            result["river_is_cached"]
        )


    # -----------------------------------------------------
    # TEST 06
    # Rechazar mediciones de Prefectura.
    # -----------------------------------------------------

    def test_reject_other_provider(self):

        a = sample(100)

        b = sample(
            1,
            5.0,
            source="prefectura_direct"
        )

        rc.latest_shn(
            [("directo", a)],
            self.db
        )

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=b
        ), patch(
            "app.services.providers.requests.get",
            return_value=remote_response(b)
        ):

            result = fetch_river()

        self.assertEqual(
            result["nivel_rio_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["river_source"],
            "hidro_html"
        )


    # -----------------------------------------------------
    # TEST 07
    # No aplicar umbrales no verificados al SHN.
    # -----------------------------------------------------

    def test_unverified_thresholds(self):

        a = sample(
            alerta_rio_m=3.3,
            evacuacion_rio_m=3.9,
            thresholds_verified=True
        )

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=a
        ), patch(
            "app.services.providers.requests.get",
            side_effect=TimeoutError()
        ):

            result = fetch_river()

        self.assertFalse(
            result["thresholds_verified"]
        )

        self.assertIsNone(
            result["alerta_rio_m"]
        )

        self.assertIsNone(
            result["evacuacion_rio_m"]
        )


    # -----------------------------------------------------
    # TEST 08
    # Dato histórico visible en la respuesta API.
    # -----------------------------------------------------

    def test_historical_api_response(self):

        a = sample(1500)

        rc.latest_shn(
            [("directo", a)],
            self.db
        )

        with patch(
            "app.services.shn.fetch_hidro",
            return_value=None
        ), patch(
            "app.services.providers.requests.get",
            side_effect=TimeoutError()
        ):

            river = fetch_river()

        with patch(
            "app.engine.semaforo.fetch_river",
            return_value=river
        ), patch(
            "app.engine.semaforo.fetch_weather",
            return_value={}
        ), patch(
            "app.engine.semaforo.fetch_smn",
            return_value={}
        ):

            result = build_estado()

        data = result["datos"]

        self.assertEqual(
            data["nivel_rio_m"],
            a["value_m"]
        )

        self.assertEqual(
            data["river_observed_at"],
            a["observed_at"]
        )

        self.assertTrue(
            data["river_is_historical"]
        )

        self.assertGreater(
            data["river_age_minutes"],
            180
        )

        self.assertIn(
            "Actualizar",
            data["river_update_message"]
        )

        self.assertNotEqual(
            result["semaforo"],
            "VERDE"
        )


# =========================================================
# PRUEBAS DE SEGURIDAD DEL SEMÁFORO
# =========================================================


class SemaforoHG001Tests(unittest.TestCase):

    def normal_data(self):

        return {

            "nivel_rio_m": 0.36,

            "river_age_minutes": 1500,

            "weather_age_minutes": 10,

            "lluvia_actual_mm": 0,

            "lluvia_24h_mm": 0,

            "intensidad_mm_h": 0,

            "lluvia_3dias_mm": 0,

            "viento_kmh": 10,

            "direccion_viento": "N",

            "alerta_smn": "sin avisos regionales",

            "smn_verificado": True,

            "thresholds_verified": False,

            "river_is_historical": True,

            "datos_faltantes": []
        }


    # -----------------------------------------------------
    # TEST 09
    # Evitar falso VERDE con datos históricos.
    # -----------------------------------------------------

    def test_no_false_green(self):

        data = self.normal_data()

        self.assertEqual(
            calcular_semaforo(data),
            "INFORMACIÓN INSUFICIENTE"
        )


    # -----------------------------------------------------
    # TEST 10
    # Una alerta meteorológica conserva el AMARILLO.
    # -----------------------------------------------------

    def test_yellow_with_historical_river(self):

        data = self.normal_data()

        data["lluvia_24h_mm"] = 45

        self.assertEqual(
            calcular_semaforo(data),
            "AMARILLO"
        )


    # -----------------------------------------------------
    # TEST 11
    # Una alerta vigente conserva el ROJO.
    # -----------------------------------------------------

    def test_red_with_historical_river(self):

        data = self.normal_data()

        data["lluvia_24h_mm"] = 90

        self.assertEqual(
            calcular_semaforo(data),
            "ROJO"
        )


if __name__ == "__main__":

    unittest.main()
