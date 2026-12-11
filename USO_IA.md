# Declaración de uso de IA

**Uso declarado.** Se usó una sola herramienta de IA generativa: Claude (Anthropic), en la aplicación de Claude. Modelo configurado: `claude-sonnet-5-5` (el modelo que respondió en cada turno puede diferir). No se usó ninguna otra herramienta de IA. Fecha de todos los usos listados: 10-12-2026. Registro actualizado a esa fecha; los usos posteriores (informe y defensa) se agregarán aquí si los hay.

No se incluyeron credenciales en las consultas. Se compartieron capturas de la terminal y salidas de MAPDL.

## 1. Entorno de trabajo y licencia de MAPDL

- **Consulta:** cómo conectar VS Code con Ansys; fallo al instalar los paquetes con Python 3.15 (no se pudo compilar `ansys-mapdl-reader`); MAPDL se cerraba al arrancar con el error FlexNet -88,309 (`System clock has been set back`).
- **Contenido incorporado:** comandos de terminal; uso de Python 3.12 para el entorno virtual; variable `MAPDL_EXECUTABLE`; corrección de la fecha de la carpeta `C:\Windows\CxSvc`, que estaba en 05-02-2044.
- **Comprobación independiente:** `python src/verificar_instalacion.py` arrancó y cerró MAPDL (`salidas\instalacion_20261210_122038`). El fallo anterior queda como evidencia en `salidas\instalacion_20261210_120005`.
- **Decisión:** se aplicó.

## 2. `src/referencia.py` y `tests/test_referencia.py`

- **Consulta:** implementar la referencia Euler-Bernoulli (eje neutro ponderado por E, rigidez D, flecha, reacciones y tensiones).
- **Contenido incorporado:** el código de `seccion()` y `referencia()`, y 16 pruebas, sin modificaciones.
- **Comprobación independiente:** cálculo a mano del caso base (ȳ = 250 mm, D = 1,7·10¹³ N·mm², flecha 3,83 mm, σ madera +1,47 MPa y hormigón -4,41 MPa) y del caso Ec = 24000 MPa; `python -m pytest -q` (21 pruebas pasan en ese momento).
- **Decisión:** se incorporó.

## 3. `apdl/modelo_base.mac`

- **Consulta:** completar el caso M1 por comandos APDL (elemento, materiales, apoyos, fuerzas nodales, solución y extracción).
- **Contenido incorporado:** los cuatro bloques completos del archivo, con parámetros nuevos `NUMAD` y `NUCON`.
- **Comprobación independiente:** documentación oficial de PLANE182 para KEYOPT(1) y KEYOPT(3); revisión de que los nodos de apoyo y de consulta, y las fuerzas nodales, coinciden con `src/malla_2d.py` en M1, M2 y M3 (resultante -q·L); ejecución real con `python src/ejecutar_apdl_base.py` (`salidas\apdl_20261210_123445_675962`): RAy = RBy ≈ 20000 N, desequilibrio ≈ 6·10⁻⁹ %, uy = -3,931 mm, comparados con la referencia analítica.
- **Decisión:** se incorporó.

## 4. `src/modelo.py` y `tests/test_modelo.py`

- **Consulta:** completar los tres bloques PyMAPDL (`propiedades`, `contorno_y_carga`, `extraer`).
- **Contenido incorporado:** el código de los tres bloques y 19 pruebas con un MAPDL simulado. Esas pruebas comprueban las órdenes que se envían, no el resultado del solver.
- **Comprobación independiente:** firmas de los métodos verificadas en el código de PyMAPDL 0.74.1 instalado en el `.venv`; `python -m pytest -q` (40 pruebas pasan); ejecución real de `python src/estudio.py --fase convergencia` (`salidas\convergencia_20261210_124405_130666`): las tres mallas en estado `ok` y M1 idéntico al caso APDL en las cinco salidas.
- **Decisión:** se incorporó.

## 5. Análisis de resultados y bitácora

- **Consulta:** interpretar los resultados de la convergencia y registrarlos en `BITACORA.md`.
- **Contenido incorporado:** el cálculo del desequilibrio, de los cambios entre mallas y de la diferencia con Euler-Bernoulli, y la redacción de tres filas de la bitácora.
- **Comprobación independiente:** las cifras se recalcularon con un script a partir de `resultados.csv` y de `resultados_apdl.json`.
- **Decisión:** se incorporó. Las conclusiones del informe deben redactarse y justificarse con estos resultados por el equipo.

## 6. `src/postproceso.py`, `tests/test_postproceso.py` y análisis del barrido

- **Consulta:** escribir el postproceso (`verificacion.csv`, tabla de convergencia, tablas LaTeX y las dos figuras) y analizar los resultados del barrido paramétrico con la malla M2.
- **Contenido incorporado:** el código del postproceso, 19 pruebas con datos sintéticos y el análisis del barrido (equilibrio, escalamiento con q, sensibilidad a Ec, diferencia con Euler-Bernoulli y una estimación gruesa del cortante), sin modificaciones. Las tolerancias de equivalencia, de escalamiento lineal y de resultante nodal son criterios propios del equipo.
