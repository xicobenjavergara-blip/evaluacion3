from pathlib import Path
from datetime import datetime
from sesion import sesion_mapdl

if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    run = root / "salidas" / ("instalacion_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    with sesion_mapdl(run) as mapdl:
        print(mapdl)
    print("Sesion local cerrada. Registro:", run)
