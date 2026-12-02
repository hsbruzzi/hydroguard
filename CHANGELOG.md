
# HydroGuard - CHANGELOG

Registro historico de versiones y modificaciones.

---

## v0.1.2 - HG-011

Fecha: 02/12/2026
Estado: Release Candidate
Prioridad: P0
Rama: fix/HG-011
Version base: v0.1.1
Commit base: 83c6f98

### Objetivo

Mejorar la precision geografica y temporal
de las alertas meteorologicas del SMN.

Evitar alertas repetitivas y la activacion
injustificada del semaforo local por avisos
correspondientes a otras zonas o periodos futuros.

### Added - Nuevas funcionalidades

- Clasificacion geografica de alertas CAP.
- Algoritmo Point in Polygon mediante Ray Casting.
- Identificacion de puntos sobre el borde.
- Conservacion de las areas oficiales afectadas.
- Agrupacion de avisos equivalentes.
- Conservacion de identificadores y enlaces CAP.
- Clasificacion de alertas locales vigentes.
- Clasificacion de alertas locales previstas.
- Clasificacion de alertas regionales.
- Identificacion de cobertura indeterminada.
- Recalculo de vigencia durante el uso de cache.
- Seccion desplegable para alertas regionales.
- Advertencias preventivas para alertas futuras.
- 32 pruebas automatizadas adicionales.
- Validacion automatica de sintaxis JavaScript.
- Workflow general de pruebas HydroGuard.

### Changed - Modificaciones

- Evaluacion geografica local mediante poligonos.
- Presentacion agrupada de alertas equivalentes.
- Evaluacion temporal de cada aviso.
- Tratamiento de actualizaciones y cancelaciones CAP.
- Interpretacion del estado del semaforo.
- Checklist operativo.
- Metadatos de las alertas SMN.
- Documentacion tecnica.
- Workflow de integracion continua.

### Fixed - Problemas tratados

- Repeticion de alertas equivalentes.
- Falta de identificacion de areas afectadas.
- Activacion del semaforo por avisos regionales.
- Activacion anticipada por alertas futuras.
- Clasificacion temporal desactualizada por cache.
- Falta de diferenciacion de cobertura geografica.

Correcciones verificadas mediante datos simulados.
Pendiente validacion con fuentes reales.

### Criterio geografico

Punto operativo de referencia:

Latitud: -34.684
Longitud: -58.342

El punto no representa la totalidad del partido
de Avellaneda.

Clasificacion:

- Local: punto incluido en un poligono CAP.
- Regional: coincidencia con envolvente regional.
- Fuera: sin coincidencia geografica.
- Indeterminada: cobertura no verificable.

La envolvente regional es una aproximacion,
no un limite exacto de cuenca hidrologica.

### Criterio operativo del semaforo

Aviso local vigente:

- CAP Minor / Moderate: AMARILLO.
- CAP Severe / Extreme: ROJO.

Aviso local previsto:

- Advertencia preventiva visible.
- No activa por si solo el semaforo actual.

Aviso regional:

- Informacion complementaria.
- No activa por si solo el semaforo local.

Cobertura indeterminada:

- Evaluacion incompleta.
- No permite confirmar VERDE.

Falla de comunicacion con SMN:

- No equivale a ausencia de alertas.
- No permite confirmar VERDE.

Los colores son criterios propios de HydroGuard.
No equivalen a los colores oficiales del SMN.

### Unchanged - Sin modificaciones

- Umbrales de riesgo hidrometrico.
- Umbrales de precipitacion.
- Fuente hidrometrica principal SHN.
- Cache persistente SQLite.
- Conservacion del ultimo dato valido.
- Proveedor Open-Meteo.
- Pronostico meteorologico.
- Contador de visitas.
- Frecuencia de actualizacion del panel.

### Validacion automatizada

Fecha: 02/12/2026, hora argentina.

Commit validado: a78f9df

GitHub Actions Run ID: 46814244384

Resultado: SUCCESS

Pruebas HG-001:

- Pruebas existentes: 22/22.

Pruebas HG-011:

- Cobertura geografica: 7/7.
- Agrupacion de alertas: 5/5.
- Adquisicion y documentos CAP: 5/5.
- Evaluacion temporal: 11/11.
- Integracion con el motor: 4/4.

Resultado total:

- Pruebas HG-001: 22/22.
- Pruebas HG-011: 32/32.
- Total: 54/54.
- Errores: 0.
- Fallas: 0.
- Tiempo de pruebas: 0.071 segundos.
- Sintaxis Python: OK.
- Sintaxis JavaScript: 2/2.

Registro:

https://github.com/hsbruzzi/hydroguard/actions/runs/46814244384

### Archivos incorporados

- backend/tests/test_smn_hg011.py

### Archivos modificados

- backend/app/services/smn.py
- backend/app/engine/semaforo.py
- backend/app/web/index.html
- .github/workflows/test-hg001.yml
- CHANGELOG.md

Actualizacion prevista:

- backend/README.md

### Limitaciones pendientes

- Validacion con avisos reales del SMN.
- Pruebas funcionales en navegador.
- Despliegue en Render.
- Evaluacion de circulos CAP.
- Ampliacion de cobertura geografica local.
- Evaluacion hidrologica de alertas regionales.
- Recuperacion de datos recientes del SHN.
- Validacion de umbrales propios del SHN.

La validacion automatizada no certifica
la disponibilidad de las fuentes externas
ni la exactitud de una prediccion de inundacion.

### Rollback

Referencia anterior: 83c6f98

---

## v0.1.1 - HG-001

Fecha: 01/12/2026
Prioridad: P0
Rama: fix/HG-001
Version base: v0.1.0
Commit base: 79359e5
Commit merge: 83c6f98

Estado al 02/12/2026:

Desplegada en Render.
Validacion operativa parcial.

### Objetivo

Mejorar la disponibilidad y confiabilidad
de la informacion hidrometrica.

### Principios de diseno aprobados

- SHN como fuente hidrometrica principal.
- Nunca borrar el ultimo dato valido.
- Nunca sustituir un dato faltante por cero.
- Nunca modificar su fecha original.
- Nunca presentar un dato historico como actual.
- Invitar al usuario a Actualizar cuando
  se muestren datos antiguos.

### Added - Nuevas funcionalidades

- Cache hidrometrica SQLite.
- Respaldo en memoria del servidor.
- Respaldo inicial shn_seed.json.
- Respaldo localStorage del navegador.
- Identificacion del origen de la medicion.
- Indicador de ultimo dato valido.
- Visualizacion de fecha, hora y antiguedad.
- Boton Actualizar junto al nivel del rio.
- Pruebas unitarias automatizadas.
- Pruebas de integracion.
- Workflow de validacion automatica.
- Registro historico de versiones.

### Changed - Modificaciones

- SHN como fuente del nivel hidrometrico.
- Consulta SHN y GitHub en paralelo.
- Seleccion de la medicion valida mas reciente.
- Escritura atomica del respaldo JSON.
- Conservacion del nivel durante la actualizacion.
- Documentacion tecnica del backend.

### Fixed - Problemas corregidos en el codigo

- Perdida del nivel ante fallas de comunicacion.
- Sustitucion por mediciones anteriores.
- Aceptacion de datos hidrometricos invalidos.
- Eliminacion preventiva del JSON de respaldo.
- Falta de identificacion de datos historicos.
- Mezcla automatica de referencias SHN y PNA.

### Unchanged - Sin modificaciones

- Umbrales de riesgo hidrometrico.
- Umbrales de precipitacion.
- Criterios de alertas SMN en v0.1.1.
- Proveedor Open-Meteo.
- Pronostico meteorologico.
- Contador de visitas.
- Frecuencia programada de actualizacion.

### Validacion automatizada

Fecha: 01/12/2026, hora argentina.

Commit validado: 93b6363

GitHub Actions Run ID: 46797549290

Resultado: SUCCESS

- Pruebas unitarias: 11/11.
- Pruebas adicionales de integracion: 11/11.
- Total: 22/22.
- Errores: 0.
- Validacion de sintaxis Python: OK.

Revalidacion HG-011:

Fecha: 02/12/2026.

Commit: a78f9df

GitHub Actions Run ID: 46814244384

Resultado HG-001: 22/22.

### Infraestructura Render

Fecha: 02/12/2026.

- Instancia paga.
- CPU: 0.5.
- RAM: 512 MB.
- Disco persistente: 1 GB.
- Punto de montaje: /var/data.
- Costo instancia: USD 7/mes.
- Costo almacenamiento: USD 0.25/mes.
- Costo base total: USD 7.25/mes.

Variable de entorno:

HYDROGUARD_RIVER_DB=/var/data/river.sqlite3

Verificaciones realizadas:

- Despliegue de HG-001.
- Existencia del archivo SQLite.
- Lectura directa del contenido.
- Visualizacion del ultimo nivel valido.
- Conservacion de la fecha original.

Medicion historica verificada:

- Fuente: SHN.
- Estacion: Buenos Aires.
- Nivel: 0.36 m.
- Fecha: 30/11/2026.
- Hora: 18:45 ART.
- Variacion: -0.04 m.
- Intervalo: 1 hora.

No corresponde a una medicion actual.

### Archivos incorporados

- backend/app/services/river_cache.py
- backend/app/services/shn_seed.json
- backend/tests/test_river_cache.py
- backend/tests/test_provider_hg001.py
- .github/workflows/test-hg001.yml
- CHANGELOG.md

### Archivos modificados

- backend/app/services/providers.py
- backend/app/engine/semaforo.py
- backend/app/web/index.html
- main.py
- .github/workflows/update-prefectura.yml
- backend/README.md

### Limitaciones pendientes

- Prueba de persistencia despues de reiniciar Render.
- Validacion funcional del boton Actualizar.
- Validacion del workflow hidrometrico en produccion.
- Recuperacion de mediciones recientes SHN.
- Validacion de umbrales propios del SHN.

### Rollback

Referencia anterior: 79359e5

---

## v0.1.0 - Baseline

Version de referencia previa a HG-001.

Funcionalidades existentes:

- Backend FastAPI.
- Aplicacion web HydroGuard.
- Nivel del Rio de la Plata.
- Datos meteorologicos Open-Meteo.
- Alertas SMN.
- Semaforo de riesgo.
- Pronostico de cinco dias.
- Actualizacion mediante GitHub Actions.
- Respaldo JSON.
- Contador de visitas.
- Prototipo Flutter.

---

Desarrollado por HSbruzzi.
