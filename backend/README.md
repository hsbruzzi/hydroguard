
# HydroGuard Avellaneda - Web App

## Version candidata v0.1.2

Sistema de seguimiento del riesgo hidrico
para Sarandi / Avellaneda, Buenos Aires, Argentina.

Ultima actualizacion: 02/12/2026.

Proyecto HydroGuard.

---

## 1. Objetivo

Monitorear condiciones hidrometeorologicas
y anticipar situaciones de riesgo de anegamiento
urbano mediante fuentes oficiales y modelos
meteorologicos.

HydroGuard es una herramienta complementaria.

No reemplaza las alertas oficiales ni las
indicaciones de las autoridades.

---

## 2. Fuentes de informacion

- SHN: nivel del Rio de la Plata.
- Open-Meteo: informacion meteorologica.
- SMN: alertas oficiales y avisos a corto plazo.
- GitHub: respaldo de mediciones hidrometricas.
- Prefectura e INA: consultas complementarias.

Fuentes principales:

SHN:

https://www.hidro.gov.ar/Oceanografia/AlturasHorarias.asp

SMN:

https://www.smn.gob.ar/alertas

Open-Meteo:

https://open-meteo.com/

INA:

https://www.ina.gob.ar/alerta/

---

## 3. Arquitectura general

Backend:

- Python 3.11.
- FastAPI.
- Uvicorn.
- SQLite.

Frontend:

- HTML.
- CSS.
- JavaScript.
- Interfaz adaptable a PC y dispositivos moviles.

Infraestructura:

- GitHub.
- GitHub Actions.
- Render.
- Disco persistente.

Flujo general:

    SHN / Open-Meteo / SMN
              |
              v
        Adquisicion de datos
              |
              v
        Validacion de fuentes
              |
              v
        Cache y procesamiento
              |
              v
        Motor del semaforo
              |
              v
          API FastAPI
              |
              v
        Panel HydroGuard

---

## 4. HG-001 - Principios de diseno

- SHN como fuente hidrometrica principal.
- Nunca borrar el ultimo dato valido.
- Nunca sustituir un dato faltante por cero.
- Nunca modificar su fecha y hora originales.
- Nunca presentar un dato historico como actual.
- Invitar al usuario a Actualizar cuando
  se muestren datos antiguos.

---

## 5. Arquitectura de respaldo hidrometrico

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

### Validacion de mediciones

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

### Referencia hidrometrica

Plano Unico de Reduccion de Sondajes
del Rio de la Plata.

No se utilizan automaticamente mediciones
de Prefectura como reemplazo del SHN,
debido a posibles diferencias de referencia.

---

## 6. HG-011 - Alertas meteorologicas SMN

Version candidata: v0.1.2.

Objetivos:

- Evitar alertas equivalentes repetidas.
- Identificar las areas afectadas.
- Diferenciar alertas locales y regionales.
- Diferenciar alertas vigentes y previstas.
- Reducir activaciones injustificadas
  del semaforo local.
- Conservar las advertencias preventivas.
- Informar fallas de disponibilidad.

### Fuentes CAP

Canal oficial de alertas:

https://ssl.smn.gob.ar/CAP/AR.php

Canal de avisos a corto plazo:

https://ssl.smn.gob.ar/feeds/CAP/avisocortoplazo/rss_acpCAP.xml

Formato:

Common Alerting Protocol - CAP 1.2.

El sistema verifica ambos canales.

Las fallas de consulta no se interpretan
como ausencia de alertas.

---

## 7. Cobertura geografica

Punto operativo de referencia:

    Latitud:  -34.684
    Longitud: -58.342

El punto corresponde a la referencia
utilizada por HydroGuard.

No representa la totalidad del partido
de Avellaneda ni una cuenca hidrologica.

### Clasificacion local

Se utiliza el algoritmo Point in Polygon
mediante Ray Casting.

Un punto situado sobre el borde
del poligono se considera incluido.

### Cobertura regional

Envolvente geografica:

    Sur:   -35.10
    Oeste: -58.60
    Norte: -34.55
    Este:  -58.10

La cobertura regional utiliza la
interseccion de envolventes.

Es una aproximacion geografica.

No representa un limite exacto de cuenca.

### Categorias geograficas

Local:

- El punto de referencia esta incluido
  en un poligono CAP.

Regional:

- Coincidencia con la envolvente regional.
- El punto local no esta incluido.

Fuera:

- Sin coincidencia geografica.

Indeterminada:

- Cobertura no verificable.
- Geometria ausente o no interpretable.

Los circulos CAP aun no se evaluan
geometricamente.

---

## 8. Agrupacion de alertas

Los avisos equivalentes se agrupan
considerando:

- Tipo de aviso.
- Evento meteorologico.
- Severidad CAP.
- Alcance geografico.
- Periodo de vigencia.
- Fecha de emision.
- Fecha efectiva.
- Fecha de inicio.
- Fecha de vencimiento.
- Descripcion.
- Instrucciones oficiales.

Se conservan:

- Areas afectadas.
- Identificadores CAP.
- Enlaces oficiales.
- Cantidad de registros agrupados.

No se agrupan avisos con diferentes
severidades, horarios o instrucciones.

Las cancelaciones y actualizaciones CAP
se procesan mediante sus referencias.

---

## 9. Vigencia de los datos

Nivel del rio:

- Vigencia operativa: hasta 180 minutos.

Meteorologia:

- Vigencia operativa: hasta 120 minutos.

SMN:

- Cache del servicio: 300 segundos.
- Antiguedad maxima de publicacion RSS:
  7200 segundos.
- Antiguedad maxima de consulta SMN
  admitida por el motor: 600 segundos.

Interfaz:

- Actualizacion automatica cada 5 minutos
  mientras la pagina esta visible.
- Actualizacion manual mediante boton.

Los datos historicos permanecen visibles,
indicando fecha, hora y antiguedad.

La vigencia de cada aviso SMN se recalcula
en cada evaluacion del motor.

Esto permite detectar cambios de periodo
aunque el documento CAP permanezca
temporalmente almacenado en cache.

---

## 10. Motor del semaforo

Estados disponibles:

- VERDE.
- AMARILLO.
- ROJO.
- INFORMACION INSUFICIENTE.

### Alertas SMN locales vigentes

CAP Minor o Moderate:

    AMARILLO

CAP Severe o Extreme:

    ROJO

### Alertas SMN locales previstas

Se presentan como advertencias preventivas.

No activan por si solas el semaforo actual.

### Alertas regionales

Se presentan como informacion complementaria.

No activan por si solas el semaforo local.

### Cobertura indeterminada

Implica una evaluacion incompleta.

No permite confirmar VERDE.

### Falla de comunicacion con SMN

No equivale a ausencia de alertas.

No permite confirmar VERDE.

### Evaluacion hidrometeorologica

Los criterios vigentes de precipitacion
pueden activar AMARILLO o ROJO
independientemente de las alertas SMN.

Una alerta local vigente puede activar
AMARILLO o ROJO aunque la informacion
hidrometrica este desactualizada.

Los datos insuficientes no permiten
confirmar condiciones seguras.

Una medicion historica no confirma
las condiciones actuales del rio.

### Umbrales

HG-001 y HG-011 no modifican los
umbrales existentes de precipitacion
ni los niveles hidrometricos configurados.

Los umbrales propios del SHN requieren
validacion independiente.

Los colores del semaforo son criterios
operativos propios de HydroGuard.

No equivalen a los colores oficiales
de las alertas del SMN.

---

## 11. Interfaz de usuario

El panel presenta:

- Semaforo HydroGuard.
- Estado de disponibilidad.
- Limitaciones de la evaluacion.
- Intensidad estimada de precipitacion.
- Lluvia acumulada en 24 horas.
- Lluvia acumulada en 3 dias.
- Nivel del Rio de la Plata.
- Tendencia hidrometrica.
- Fecha y antiguedad de las mediciones.
- Velocidad y direccion del viento.
- Alertas locales vigentes.
- Alertas locales previstas.
- Alertas de cobertura indeterminada.
- Alertas regionales desplegables.
- Pronostico de cinco dias.
- Panorama regional y climatico.
- Acceso a fuentes oficiales.
- Checklist operativo.
- Contador de visitas.

---

## 12. Persistencia en Render

Configuracion al 02/12/2026:

- Instancia paga.
- CPU: 0.5.
- RAM: 512 MB.
- Disco persistente: 1 GB.
- Punto de montaje: /var/data.

Costo base mensual:

- Instancia: USD 7.00.
- Almacenamiento: USD 0.25.
- Total: USD 7.25.

No incluye impuestos ni otros cargos.

### Variable de entorno

    HYDROGUARD_RIVER_DB

Ruta configurada en produccion:

    /var/data/river.sqlite3

Ruta predeterminada sin configuracion:

    /tmp/hydroguard/river.sqlite3

Variable de entorno en Render:

    HYDROGUARD_RIVER_DB=/var/data/river.sqlite3

### Verificacion del almacenamiento

Desde Render Shell:

    ls -lh /var/data/

Consulta de solo lectura:

    python -c "import sqlite3; db=sqlite3.connect('file:/var/data/river.sqlite3?mode=ro',uri=True); print(db.execute('SELECT payload FROM latest').fetchone())"

Verificaciones realizadas:

- Existencia del archivo SQLite.
- Lectura de la ultima medicion valida.
- Conservacion de la fecha original.

Pendiente:

- Confirmar persistencia despues de
  reiniciar o reemplazar la instancia.

El contador de visitas conserva su
configuracion independiente.

Su migracion al almacenamiento
persistente queda pendiente.

---

## 13. Actualizacion mediante GitHub Actions

Workflow hidrometrico:

    .github/workflows/update-prefectura.yml

Frecuencia programada:

    Cada 5 minutos.

Archivo de respaldo:

    cache/prefectura_latest.json

Se conserva el nombre por compatibilidad.

El archivo contiene mediciones del SHN.

Si falla la consulta, se conserva
el ultimo dato valido publicado.

La frecuencia efectiva depende de
la disponibilidad de GitHub Actions.

---

## 14. API del backend

Endpoints principales:

    GET /

Interfaz web de HydroGuard.

    GET /estado

Estado hidrometeorologico y evaluacion
del semaforo en formato JSON.

    GET /health

Comprobacion basica del servicio.

    POST /visitas

Registro de consultas y navegadores activos.

El endpoint /health no certifica por si solo
la disponibilidad de las fuentes externas.

### Campos SMN incorporados en HG-011

    smn_avisos
    smn_locales_vigentes
    smn_locales_previstos
    smn_regionales
    smn_indeterminados
    smn_punto_local
    smn_cantidad_original
    smn_cantidad_agrupada
    smn_verificado
    smn_consultado_at
    smn_criterio
    smn_cobertura
    smn_fuentes
    smn_errores

---

## 15. Pruebas automatizadas

Desde el directorio backend:

    python -m unittest discover -s tests -v

Archivos:

    tests/test_river_cache.py

    tests/test_provider_hg001.py

    tests/test_smn_hg011.py

Workflow general:

    .github/workflows/test-hg001.yml

Nombre:

    HydroGuard Automated Tests

Ejecucion automatica:

- Push sobre main.
- Push sobre ramas fix.
- Push sobre ramas feature.
- Pull Request hacia main.
- Ejecucion manual.

Validaciones:

- Sintaxis Python.
- Sintaxis JavaScript.
- Pruebas unitarias.
- Pruebas de integracion.

### Resultados HG-001

Pruebas originales:

    22/22 aprobadas.

### Resultados HG-011

Fecha: 02/12/2026.

Commit validado:

    a78f9df

GitHub Actions Run ID:

    46814244384

Resultado:

    SUCCESS

Cobertura geografica:

    7/7

Agrupacion de alertas:

    5/5

Adquisicion y documentos CAP:

    5/5

Evaluacion temporal:

    11/11

Integracion con el motor:

    4/4

Resultado acumulado:

    HG-001: 22/22
    HG-011: 32/32

    TOTAL: 54/54

    Errores: 0
    Fallas: 0

    Ran 54 tests in 0.071s

    OK

Sintaxis JavaScript:

    Script 1: OK
    Script 2: OK

Registro de ejecucion:

https://github.com/hsbruzzi/hydroguard/actions/runs/46814244384

Las pruebas utilizan datos simulados.

No requieren conexiones reales con SHN
ni con los canales SMN.

No certifican el funcionamiento de
las fuentes externas ni la exactitud
de una prediccion de inundacion.

---

## 16. Como correrlo en Windows

1. Abrir una consola en backend.

2. Crear el entorno virtual, si no existe:

       python -m venv .venv

3. Activar el entorno virtual:

       .venv\Scripts\activate.bat

4. Instalar dependencias:

       pip install -r requirements.txt

5. Levantar el backend:

       uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

### Que abrir

PC:

http://localhost:8000

iPhone:

http://IP_DE_TU_PC:8000

Ambos dispositivos deben estar
en la misma red Wi-Fi.

### Como ver la IP de tu PC

Ejecutar:

    ipconfig

Buscar la direccion IPv4
del adaptador Wi-Fi.

---

## 17. Instalar en pantalla de inicio del iPhone

1. Abrir HydroGuard en Safari.

2. Seleccionar Compartir.

3. Agregar a pantalla de inicio.

---

## 18. Limitaciones y trabajos pendientes

HG-001:

- Persistencia efectiva despues de reiniciar.
- Validacion funcional del boton Actualizar.

HG-011:

- Validacion con documentos reales SMN.
- Pruebas funcionales en navegador.
- Evaluacion de circulos CAP.
- Validacion del despliegue.

HG-002:

- Recuperacion de mediciones recientes SHN.
- Diagnostico del proveedor hidrometrico.

Otros trabajos pendientes:

- Validacion de umbrales propios del SHN.
- Monitoreo de disponibilidad de fuentes.
- Persistencia del contador de visitas.
- Evaluacion de cobertura hidrologica regional.
- Sistema de notificaciones preventivas.

---

## 19. Control de versiones

v0.1.0:

- Version inicial de referencia.

v0.1.1 - HG-001:

- Conservacion del ultimo dato valido.
- Respaldo hidrometrico persistente.
- Desplegada en Render.
- Validacion operativa parcial.

v0.1.2 - HG-011:

- Clasificacion de alertas SMN.
- Agrupacion de avisos equivalentes.
- Evaluacion geografica y temporal.
- 54 pruebas automatizadas aprobadas.
- Release Candidate.

Consultar CHANGELOG.md para conocer
el historial detallado de modificaciones.

---

## 20. Aplicacion online

https://hydroguard-gky2.onrender.com/

## 21. Repositorio

https://github.com/hsbruzzi/hydroguard

## 22. Desarrollo

HSbruzzi - HydroGuard
