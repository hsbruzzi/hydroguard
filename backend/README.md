
# HydroGuard Avellaneda - Web App

## Version candidata v0.1.1

Sistema de seguimiento del riesgo hidrico
para Sarandi / Avellaneda, Buenos Aires, Argentina.

## Fuentes de informacion

- SHN: nivel del Rio de la Plata.
- Open-Meteo: informacion meteorologica.
- SMN: alertas oficiales y avisos a corto plazo.
- GitHub: respaldo de mediciones hidrometricas.
- Prefectura e INA: consultas complementarias.

## HG-001 - Principios de diseno

- SHN como fuente hidrometrica principal.
- Nunca borrar el ultimo dato valido.
- Nunca sustituir un dato faltante por cero.
- Nunca modificar su fecha y hora originales.
- Nunca presentar un dato historico como actual.
- Invitar al usuario a Actualizar cuando
  se muestren datos antiguos.

## Arquitectura de respaldo hidrometrico

El sistema selecciona la medicion valida
mas reciente disponible entre:

1. Consulta directa al SHN.
2. Respaldo remoto en GitHub.
3. Base de datos SQLite.
4. Memoria del servidor.
5. Archivo inicial shn_seed.json.

El navegador conserva adicionalmente
la ultima medicion valida recibida
mediante localStorage.

## Validacion de mediciones

Se verifica:

- Fuente SHN.
- Estacion Buenos Aires.
- Referencia hidrometrica.
- Unidad de medida.
- Valor numerico finito.
- Fecha y zona horaria.
- Orden cronologico.

Las mediciones incorrectas o anteriores
no reemplazan al ultimo dato valido.

## Vigencia de los datos

- Nivel del rio: hasta 180 minutos.
- Meteorologia: hasta 120 minutos.
- Actualizacion automatica: cada 5 minutos
  mientras la pagina esta visible.
- Actualizacion manual: boton Actualizar.

Los datos historicos permanecen visibles,
indicando fecha, hora y antiguedad.

## Semaforo

Estados disponibles:

- VERDE
- AMARILLO
- ROJO
- INFORMACION INSUFICIENTE

HG-001 no modifica los umbrales de riesgo.

Una medicion historica no confirma
las condiciones actuales del rio.

Las alertas meteorologicas vigentes pueden
activar AMARILLO o ROJO aunque la informacion
hidrometrica este desactualizada.

Los umbrales hidrometricos propios del SHN
requieren validacion independiente.

## Persistencia en Render

Variable de entorno:

HYDROGUARD_RIVER_DB

Ruta predeterminada:

/tmp/hydroguard/river.sqlite3

Para garantizar la persistencia entre
reemplazos de instancias se requiere
un volumen persistente en Render.

Ejemplo, si el volumen se monta en /var/data:

HYDROGUARD_RIVER_DB=/var/data/river.sqlite3

Sin volumen persistente, se recuperaran
los respaldos disponibles en GitHub,
el archivo inicial y, cuando corresponda,
el almacenamiento local del navegador.

Una medicion mas reciente almacenada
unicamente en el servidor temporal
podria perderse al reemplazar la instancia.

## Actualizacion mediante GitHub Actions

Workflow:

.github/workflows/update-prefectura.yml

Frecuencia programada: cada 5 minutos.

Archivo de respaldo:

cache/prefectura_latest.json

Se conserva el nombre por compatibilidad.
El archivo contiene mediciones del SHN.

Si falla la consulta, se conserva
el ultimo dato valido publicado.

La frecuencia efectiva depende de
la disponibilidad de GitHub Actions.

## Pruebas automatizadas

Desde el directorio backend:

    python -m unittest discover -s tests -v

Archivos:

- tests/test_river_cache.py
- tests/test_provider_hg001.py

Workflow:

.github/workflows/test-hg001.yml

Primera validacion HG-001:

- Fecha: 01/12/2026, hora argentina.
- Commit: 93b6363
- Pruebas ejecutadas: 22
- Pruebas aprobadas: 22
- Errores: 0

Las pruebas utilizan datos simulados
y no requieren conectividad con SHN.

Pendiente: validacion visual y
persistencia efectiva en Render.

## Como correrlo en Windows

1. Abrir una consola en backend.
2. Activar el entorno virtual:

       .venv\Scripts\activate.bat

3. Instalar dependencias:

       pip install -r requirements.txt

4. Levantar el backend:

       uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

## Que abrir

- PC: http://localhost:8000
- iPhone: http://IP_DE_TU_PC:8000

Ambos dispositivos deben estar
en la misma red Wi-Fi.

## Como ver la IP de tu PC

Ejecutar:

    ipconfig

Buscar la direccion IPv4
del adaptador Wi-Fi.

## Instalar en pantalla de inicio del iPhone

1. Abrir HydroGuard en Safari.
2. Seleccionar Compartir.
3. Agregar a pantalla de inicio.

## Aplicacion online

https://hydroguard-gky2.onrender.com/

## Repositorio

https://github.com/hsbruzzi/hydroguard

## Desarrollo

HSbruzzi - HydroGuard
