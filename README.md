# H03 | Viga bicapa automatizada en APDL y PyMAPDL
Modelo obligatorio 2D de ancho común 200 mm. No sustituya esta geometría por una sección de anchos distintos.
Se suministran datos, conectividad conforme, distribución consistente de la carga y gestión de casos.
Se evalúan los bloques mecánicos que usted complete, su verificación e interpretación.

1. Lea la consigna de Moodle y `CONTRATO_RESULTADOS.md`. Ejecute `python -m pytest -q`.
2. Complete `apdl/modelo_base.mac` y ejecute `python src/ejecutar_apdl_base.py` (M1).
3. Complete `src/modelo.py`: propiedades, contorno/carga y extracción. Complete `src/referencia.py` por separado.
4. Ejecute `python src/estudio.py --fase convergencia`. Compare M1 con el caso APDL.
5. Justifique la malla elegida y ejecute, por ejemplo, `python src/estudio.py --fase parametrico --malla M2` (no elija M2 sin evidencia).
6. Agregue `src/postproceso.py` para regenerar verificacion.csv, tabla de convergencia y figuras desde los CSV, sin valores pegados manualmente.
7. Congele producto e informe antes del cuestionario. Cada integrante entregará su defensa individual usando `defensa/main.tex`.

Los `NotImplementedError` son deliberados. El lanzador marca los casos fallidos y no los transforma en ceros válidos.
La equivalencia APDL/PyMAPDL debe explicarse con al menos tres bloques: materiales/elementos, cargas/restricciones, resultados.
La automatización evaluada utiliza métodos PyMAPDL y funciones; no basta envolver un script opaco con `mapdl.input`.
## Entorno y ejecución
Abra la carpeta de la actividad (no una carpeta superior) en VS Code. Use el intérprete del entorno del laboratorio.
Para un entorno propio: `python -m venv .venv`, active ese entorno y ejecute `python -m pip install -r requirements.txt`.
En Windows puede ejecutar `.venv\Scripts\python.exe` sin cambiar la política de PowerShell. En Linux use `.venv/bin/python`.
Las actividades T06, T07 y H03 necesitan un motor MAPDL instalado y una licencia accesible. El paquete Python no los incluye.
El lanzador suministrado inicia y cierra solo su propia sesión local. Para un servidor del laboratorio utilice el acceso provisto por el docente.
No comparta credenciales ni exponga puertos del solver. No ejecute código recibido sin revisarlo.
Los bloques PENDIENTE/NotImplementedError son trabajo del estudiante, no fallos del entorno.

## Informe y entrega
Reutilice `informe/main.tex`: es la plantilla U1 con el contenido orientador actualizado.
Conserve `README.md`, entradas, código, CSV, logs y versiones. Incluya el PDF compilado y todas sus fuentes.
Complete `entrega.json` y `USO_IA.md`; copie la URL real del repositorio y el hash completo del commit evaluado.
No incluya `.venv`, `.git`, credenciales ni archivos binarios grandes del solver. Los logs textuales sí se entregan.
Las tolerancias comprueban resultados; no confunda un test que pasa con validación experimental.

## Preentrega
Ejecute `python verificar_entrega.py .` para detectar archivos faltantes; no ejecuta el código ni reemplaza la rúbrica. Las advertencias son de estructura, no una nota.
Tras verificar su entorno, registre sus versiones con `python -m pip freeze > requirements-lock.txt`. No incluya `.venv` en la entrega.
