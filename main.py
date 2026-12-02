
"""
HydroGuard - Actualizador hidrométrico
HG-001 - Version candidata v0.1.1

Conservación del último dato válido del SHN.
"""

import json
import os

from pathlib import Path
from tempfile import NamedTemporaryFile

from hidro_fetch import fetch_hidro

from backend.app.services.river_cache import (
    observation,
    read_json,
    validate_shn
)


CACHE = Path("cache/prefectura_latest.json")


# =========================================================
# ALMACENAMIENTO SEGURO
# =========================================================


def save_data(data, path=CACHE):

    path = Path(path)

    path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    filename = None

    try:

        # Primero escribir en un archivo temporal.
        # El archivo anterior permanece intacto.

        with NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            delete=False
        ) as tmp:

            filename = tmp.name

            json.dump(
                data,
                tmp,
                ensure_ascii=False,
                indent=2,
                allow_nan=False
            )

            tmp.flush()

            os.fsync(tmp.fileno())

        # Reemplazo atómico del archivo anterior.

        os.replace(
            filename,
            path
        )

    finally:

        if filename:

            Path(filename).unlink(
                missing_ok=True
            )


# =========================================================
# ACTUALIZACIÓN DEL NIVEL DEL RÍO
# =========================================================


def main(path=CACHE):

    print("=== HydroGuard Update ===")
    print("HG-001 - Fuente principal: SHN")

    # 1. Recuperar la última medición almacenada.

    previous = read_json(path)

    if previous is not None:

        print(
            "Último nivel válido:",
            previous["value_m"],
            "m"
        )

        print(
            "Fecha de medición:",
            previous["observed_at"]
        )

    # 2. Consultar SHN.

    print("Consultando SHN...")

    data = validate_shn(
        fetch_hidro()
    )

    # 3. Si falla SHN, conservar el dato anterior.

    if data is None:

        print("ERROR: SHN no disponible o dato inválido.")
        print("Se conserva el último dato válido.")

        raise SystemExit(1)

    # 4. Evitar retrocesos en la fecha de medición.

    if previous is not None:

        new_date = observation(data)

        old_date = observation(previous)

        if new_date < old_date:

            print(
                "ERROR: SHN devolvió una medición anterior."
            )

            print(
                "Se conserva la medición más reciente."
            )

            raise SystemExit(1)

        if new_date == old_date:

            print("Sin nueva medición.")

            print(
                "No se modifica el dato almacenado."
            )

            return

    # 5. Guardar únicamente una nueva medición válida.

    save_data(
        data,
        path
    )

    print("OK: JSON SHN actualizado.")

    print(
        "Nivel:",
        data["value_m"],
        "m"
    )

    print(
        "Fecha original:",
        data["observed_at"]
    )


if __name__ == "__main__":

    main()
