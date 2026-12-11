"""Lanzador local. Se usa solo para controlar sesiones; no resuelve el modelo."""
from contextlib import contextmanager
from pathlib import Path
import os
import platform
from importlib.metadata import version

@contextmanager
def sesion_mapdl(directory):
    from ansys.mapdl.core import launch_mapdl
    directory = Path(directory).resolve()
    directory.mkdir(parents=True, exist_ok=True)
    options = dict(run_location=str(directory), nproc=2)
    exe = os.environ.get("MAPDL_EXECUTABLE")
    if exe:
        options["exec_file"] = exe
    mapdl = launch_mapdl(**options)
    try:
        mapdl.open_apdl_log(str(directory / "comandos.log"))
        (directory / "versiones.txt").write_text(
            f"Python={platform.python_version()}\n"
            f"PyMAPDL={version('ansys-mapdl-core')}\n{mapdl}\n",
            encoding="utf-8")
        yield mapdl
    finally:
        mapdl.exit()
