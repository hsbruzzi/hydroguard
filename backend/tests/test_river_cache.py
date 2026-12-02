
"""
HydroGuard - Pruebas unitarias HG-001
Validación y conservación del último dato SHN.
"""

import json
import tempfile
import unittest

from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from app.services import river_cache as rc


# =========================================================
# GENERADOR DE MEDICIONES PARA PRUEBAS
# =========================================================


def sample(minutes=10, level=0.36, **changes):

    result = {

        "source": "hidro_html",

        "source_name": (
            "Servicio de Hidrografía Naval"
        ),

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


# =========================================================
# PRUEBAS HG-001
# =========================================================


class RiverCacheTests(unittest.TestCase):

    def setUp(self):

        self.tmp = tempfile.TemporaryDirectory()

        self.db = (
            Path(self.tmp.name)
            / "test.sqlite3"
        )

        self.seed = patch.object(
            rc,
            "SEED",
            Path(self.tmp.name) / "absent.json"
        )

        self.seed.start()

        rc._MEMORY.clear()


    def tearDown(self):

        self.seed.stop()

        self.tmp.cleanup()

        rc._MEMORY.clear()


    def get(self, *items):

        return rc.latest_shn(
            items,
            self.db
        )[0]


    # -----------------------------------------------------
    # TEST 01
    # Almacenar una medición válida.
    # -----------------------------------------------------

    def test_store_valid_reading(self):

        a = sample()

        result = self.get(
            ("directo", a)
        )

        self.assertEqual(
            result["value_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["observed_at"],
            a["observed_at"]
        )


    # -----------------------------------------------------
    # TEST 02
    # Recuperar después de reiniciar el proceso.
    # -----------------------------------------------------

    def test_restart_recovery(self):

        a = sample()

        self.get(
            ("directo", a)
        )

        # Simular pérdida de memoria RAM.

        rc._MEMORY.clear()

        result = self.get()

        self.assertEqual(
            result["value_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["observed_at"],
            a["observed_at"]
        )


    # -----------------------------------------------------
    # TEST 03
    # Una medición antigua no reemplaza una nueva.
    # -----------------------------------------------------

    def test_older_reading(self):

        a = sample(10, 0.36)

        b = sample(50, 0.90)

        self.get(
            ("directo", a)
        )

        result = self.get(
            ("directo", b)
        )

        self.assertEqual(
            result["value_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["observed_at"],
            a["observed_at"]
        )


    # -----------------------------------------------------
    # TEST 04
    # Rechazar mediciones incorrectas.
    # -----------------------------------------------------

    def test_invalid_readings(self):

        a = sample()

        self.get(
            ("directo", a)
        )

        invalid = [

            None,

            {},

            sample(1, None),

            sample(1, float("nan")),

            sample(1, float("inf")),

            sample(1, True),

            sample(-10, 5),

            sample(
                1, 4,
                source="prefectura"
            ),

            sample(
                1, 4,
                reference="otro cero"
            ),

            sample(
                1, 4,
                station="otra estacion"
            ),

            sample(
                1, 4,
                unit="cm"
            ),

            sample(
                1, 4,
                observed_at="fecha invalida"
            ),

            sample(
                1, 4,
                observed_at="2026-11-30T18:45:00"
            ),
        ]

        for b in invalid:

            with self.subTest(reading=b):

                result = self.get(
                    ("directo", b)
                )

                self.assertEqual(
                    result["value_m"],
                    a["value_m"]
                )

                self.assertEqual(
                    result["observed_at"],
                    a["observed_at"]
                )


    # -----------------------------------------------------
    # TEST 05
    # No modificar una medición de igual fecha.
    # -----------------------------------------------------

    def test_same_timestamp(self):

        a = sample()

        self.get(
            ("directo", a)
        )

        b = dict(
            a,
            value_m=5.0
        )

        result = self.get(
            ("directo", b)
        )

        self.assertEqual(
            result["value_m"],
            a["value_m"]
        )


    # -----------------------------------------------------
    # TEST 06
    # Aceptar una medición nueva.
    # -----------------------------------------------------

    def test_newer_reading(self):

        a = sample(50, 0.36)

        b = sample(1, 0.42)

        self.get(
            ("directo", a)
        )

        result = self.get(
            ("github", b)
        )

        self.assertEqual(
            result["value_m"],
            b["value_m"]
        )

        self.assertEqual(
            result["observed_at"],
            b["observed_at"]
        )


    # -----------------------------------------------------
    # TEST 07
    # Cero real es válido; dato faltante no es cero.
    # -----------------------------------------------------

    def test_zero_and_missing(self):

        self.assertIsNone(
            self.get()
        )

        a = sample(1, 0.0)

        result = self.get(
            ("directo", a)
        )

        self.assertEqual(
            result["value_m"],
            0.0
        )


    # -----------------------------------------------------
    # TEST 08
    # Conservar fecha original de datos históricos.
    # -----------------------------------------------------

    def test_historical_timestamp(self):

        a = sample(1500)

        self.get(
            ("github", a)
        )

        result = self.get()

        self.assertEqual(
            result["observed_at"],
            a["observed_at"]
        )


    # -----------------------------------------------------
    # TEST 09
    # Recuperar la semilla inicial.
    # -----------------------------------------------------

    def test_seed_recovery(self):

        seed = (
            Path(self.tmp.name)
            / "seed.json"
        )

        a = sample(1500)

        seed.write_text(

            json.dumps(a),

            encoding="utf-8"
        )

        with patch.object(
            rc,
            "SEED",
            seed
        ):

            result = self.get()

        self.assertEqual(
            result["value_m"],
            a["value_m"]
        )

        self.assertEqual(
            result["observed_at"],
            a["observed_at"]
        )


    # -----------------------------------------------------
    # TEST 10
    # Mantener información ante fallos del disco.
    # -----------------------------------------------------

    def test_storage_failure(self):

        a = sample()

        self.get(
            ("directo", a)
        )

        with patch.object(

            rc.sqlite3,

            "connect",

            side_effect=rc.sqlite3.OperationalError(
                "Disco no disponible"
            )
        ):

            data, origin, error = rc.latest_shn(
                [],
                self.db
            )

        self.assertIsNotNone(error)

        self.assertEqual(
            data["observed_at"],
            a["observed_at"]
        )

        self.assertEqual(
            data["value_m"],
            a["value_m"]
        )


    # -----------------------------------------------------
    # TEST 11
    # Identificar correctamente el origen.
    # -----------------------------------------------------

    def test_reading_origin(self):

        a = sample()

        data, origin, error = rc.latest_shn(
            [("directo", a)],
            self.db
        )

        self.assertEqual(
            origin,
            "directo"
        )

        self.assertIsNone(error)

        data, origin, error = rc.latest_shn(
            [],
            self.db
        )

        self.assertNotEqual(
            origin,
            "directo"
        )

        self.assertEqual(
            data["observed_at"],
            a["observed_at"]
        )


if __name__ == "__main__":

    unittest.main()
