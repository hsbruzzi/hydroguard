
# HydroGuard - CHANGELOG

Registro historico de versiones y modificaciones.

---

## v0.1.1 - HG-001

Fecha: 01/12/2026
Estado: Release Candidate
Prioridad: P0
Rama: fix/HG-001
Version base: v0.1.0
Commit base: 79359e5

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
- Criterios de alertas SMN.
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

- Validacion del despliegue en Render.
- Verificacion visual de la interfaz.
- Verificacion del boton Actualizar.
- Validacion del workflow hidrometrico en produccion.
- Configuracion de almacenamiento persistente.
- Validacion de umbrales propios del SHN.

Sin almacenamiento persistente, una medicion
guardada exclusivamente en la instancia temporal
de Render podria perderse al reemplazarla.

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
