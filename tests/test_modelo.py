"""Pruebas de src/modelo.py con un MAPDL simulado (no necesitan MAPDL ni licencia).

Comprueban QUE ordenes envia cada bloque y con que valores: restricciones,
resultante de la carga y seleccion por material. NO validan el resultado del
solver: eso solo lo comprueba una ejecucion real (estudio.py / ejecutar_apdl_base.py).
"""
import contextlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import pytest
from malla_2d import crear_malla
from modelo import contorno_y_carga, ejecutar_caso, extraer, propiedades
from estudio import FIELDS

ROOT = Path(__file__).resolve().parents[1]
P = json.loads((ROOT / 'datos/modelo.json').read_text())
MALLAS = [(40, 6, 2), (80, 12, 4), (160, 24, 8)]


class MapdlFalso:
    """Registra cada llamada como (nombre, argumentos); get_value lee de un dict."""

    def __init__(self, valores=None):
        self.llamadas = []
        self.valores = valores or {}

    @property
    def non_interactive(self):
        return contextlib.nullcontext()

    def get_value(self, entity='', entnum='', item1='', it1num='', **kw):
        clave = (entity, entnum, item1, it1num)
        self.llamadas.append(('get_value', clave))
        return self.valores[clave]

    def __getattr__(self, nombre):
        if nombre.startswith('__'):
            raise AttributeError(nombre)

        def comando(*args, **kw):
            self.llamadas.append((nombre, args))
        return comando


def de(m, nombre):
    """Argumentos de todas las llamadas a un comando, en orden."""
    return [a for n, a in m.llamadas if n == nombre]


def valores_para(mal):
    return {
        ('NODE', mal.consulta_u, 'U', 'Y'): -3.9,
        ('NODE', mal.apoyo_a, 'RF', 'FY'): 20000.0,
        ('NODE', mal.apoyo_b, 'RF', 'FY'): 19999.0,
        ('NODE', mal.consulta_m, 'S', 'X'): 1.46,
        ('NODE', mal.consulta_c, 'S', 'X'): -4.40,
    }


def test_propiedades_envia_elemento_espesor_y_materiales():
    m = MapdlFalso()
    propiedades(m, P, 36000.0)
    assert m.llamadas[0] == ('et', (1, 'PLANE182'))
    assert de(m, 'keyopt') == [(1, 1, 2), (1, 3, 3)]
    assert de(m, 'r') == [(1, 200.0)]
    assert de(m, 'mp') == [('EX', 1, 10000.0), ('PRXY', 1, 0.3), ('EX', 2, 36000.0), ('PRXY', 2, 0.2)]
    assert [n for n, _ in m.llamadas][-2:] == ['type', 'real']
    assert de(m, 'type') == [(1,)] and de(m, 'real') == [(1,)]


@pytest.mark.parametrize('nx,nym,nyc', MALLAS)
def test_contorno_solo_las_tres_restricciones(nx, nym, nyc):
    m = MapdlFalso()
    contorno_y_carga(m, crear_malla(nx, nym, nyc), 8.0)
    assert de(m, 'd') == [(1, 'UX', 0), (1, 'UY', 0), (nx + 1, 'UY', 0)]


@pytest.mark.parametrize('q', [6.4, 8.0, 9.6])
@pytest.mark.parametrize('nx,nym,nyc', MALLAS)
def test_carga_resultante_momento_y_extremos(nx, nym, nyc, q):
    mal = crear_malla(nx, nym, nyc)
    m = MapdlFalso()
    contorno_y_carga(m, mal, q)
    fs = de(m, 'f')
    assert [n for n, _, _ in fs] == list(mal.superiores)           # solo el borde superior
    assert all(lab == 'FY' for _, lab, _ in fs)
    assert sum(v for _, _, v in fs) == pytest.approx(-q * 5000.0)   # resultante -q*L
    assert sum(mal.nodos[n - 1, 1] * v for n, _, v in fs) == pytest.approx(-q * 5000.0 ** 2 / 2)
    assert fs[0][2] == pytest.approx(fs[1][2] / 2) == pytest.approx(fs[-1][2])   # mitad en extremos
    assert all(v < 0 for _, _, v in fs)                              # hacia -Y


def test_fcum_antes_de_las_fuerzas_y_restaura_seleccion():
    m = MapdlFalso()
    contorno_y_carga(m, crear_malla(40, 6, 2), 8.0)
    nombres = [n for n, _ in m.llamadas]
    assert de(m, 'fcum') == [('REPL',)]
    assert nombres.index('fcum') < nombres.index('f')
    assert m.llamadas[-1] == ('allsel', ('ALL',))


def test_extraer_consulta_los_nodos_indicados_y_conserva_signos():
    mal = crear_malla(40, 6, 2)
    m = MapdlFalso(valores_para(mal))
    out = extraer(m, mal)
    assert out == dict(u_c_mm=-3.9, RAy_N=20000.0, RBy_N=19999.0, sx_m_MPa=1.46, sx_c_MPa=-4.40)


def test_extraer_selecciona_cada_material_antes_de_leer_sx():
    mal = crear_malla(40, 6, 2)
    m = MapdlFalso(valores_para(mal))
    extraer(m, mal)
    seq = [(n, a) for n, a in m.llamadas
           if n in ('esel', 'nsle', 'allsel') or (n == 'get_value' and a[2] == 'S')]
    assert seq == [
        ('esel', ('S', 'MAT', '', 1)), ('nsle', ('S',)),
        ('get_value', ('NODE', mal.consulta_m, 'S', 'X')), ('allsel', ('ALL',)),
        ('esel', ('S', 'MAT', '', 2)), ('nsle', ('S',)),
        ('get_value', ('NODE', mal.consulta_c, 'S', 'X')), ('allsel', ('ALL',)),
    ]


def test_extraer_restaura_la_seleccion_si_falla_una_consulta():
    mal = crear_malla(40, 6, 2)
    sin_sx = {k: v for k, v in valores_para(mal).items() if k[2] != 'S'}
    m = MapdlFalso(sin_sx)
    with pytest.raises(KeyError):
        extraer(m, mal)
    assert m.llamadas[-1] == ('allsel', ('ALL',))


@pytest.mark.parametrize('nx,nym,nyc,ne', [(40, 6, 2, 320), (80, 12, 4, 1280)])
def test_ejecutar_caso_devuelve_solo_campos_del_csv(tmp_path, nx, nym, nyc, ne):
    mal = crear_malla(nx, nym, nyc)
    m = MapdlFalso(valores_para(mal))
    out = ejecutar_caso(m, P, dict(nx=nx, nym=nym, nyc=nyc), 8.0, 30000.0, tmp_path / 'caso.out')
    assert set(out) <= set(FIELDS)                       # DictWriter rechazaria claves extra
    assert out['nelem'] == ne and out['nnodos'] == (nx + 1) * (nym + nyc + 1)
    assert (tmp_path / 'caso.out').exists()
