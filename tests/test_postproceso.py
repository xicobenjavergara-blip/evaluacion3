"""Pruebas del postproceso (src/postproceso.py).

Usan resultados sinteticos construidos a partir de la referencia analitica, sin
MAPDL: comprueban que cada verificacion detecta lo que debe detectar (casos que
cumplen y casos que no), no que el solver este bien. La verificacion del solver
es la ejecucion real documentada en salidas/ y BITACORA.md.
"""
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))

import postproceso as pp  # noqa: E402
from malla_2d import crear_malla  # noqa: E402
from referencia import referencia  # noqa: E402

P = json.loads((ROOT / 'datos/modelo.json').read_text(encoding='utf-8'))
MALLAS = {'M1': (40, 6, 2), 'M2': (80, 12, 4), 'M3': (160, 24, 8)}
FIELDS = ['caso', 'malla', 'nx', 'nym', 'nyc', 'q_N_mm', 'Ec_MPa', 'estado', 'error',
          'nelem', 'nnodos', 'u_c_mm', 'RAy_N', 'RBy_N', 'sx_m_MPa', 'sx_c_MPa', 'log']


def fila(caso, malla, q, Ec, factor_u=1.03, estado='ok'):
    """Fila 'del motor' sintetica: referencia analitica con la flecha escalada."""
    nx, nym, nyc = MALLAS[malla]
    ref = referencia(P, q, Ec)
    m = crear_malla(nx, nym, nyc, P['L_mm'], P['hm_mm'], P['hc_mm'])
    r = dict(caso=caso, malla=malla, nx=nx, nym=nym, nyc=nyc, q_N_mm=q, Ec_MPa=Ec,
             estado=estado, error='', nelem=len(m.elementos), nnodos=len(m.nodos),
             u_c_mm=-factor_u * ref['flecha_mm'], RAy_N=ref['RAy_N'], RBy_N=ref['RBy_N'],
             sx_m_MPa=ref['sx_m_MPa'], sx_c_MPa=ref['sx_c_MPa'], log=caso + '.out')
    if estado != 'ok':
        r.update(error='RuntimeError: simulado', nelem='', nnodos='', u_c_mm='', RAy_N='',
                 RBy_N='', sx_m_MPa='', sx_c_MPa='')
    return r


def conv_ok():
    q, Ec = P['q_N_mm'], P['Ec_MPa']
    return [fila('CONV_M1', 'M1', q, Ec, 1.020), fila('CONV_M2', 'M2', q, Ec, 1.025),
            fila('CONV_M3', 'M3', q, Ec, 1.030)]


def par_ok():
    out = []
    for i, q in enumerate((6.4, 8.0, 9.6), 1):
        for j, Ec in enumerate((24000.0, 30000.0, 36000.0), 1):
            out.append(fila(f'P{i}{j}', 'M2', q, Ec, 1.025))
    return out


def apdl_de(m1):
    return dict(UMID=m1['u_c_mm'], RAY=m1['RAy_N'], RBY=m1['RBy_N'],
                SXM=m1['sx_m_MPa'], SXC=m1['sx_c_MPa'])


def filas(prueba_prefijo, resultado):
    return [f for f in resultado if f['prueba'].startswith(prueba_prefijo)]


def cumples(prueba_prefijo, resultado):
    return {f['cumple'] for f in filas(prueba_prefijo, resultado)}


def test_todo_cumple_con_datos_consistentes():
    conv = conv_ok()
    res = pp.verificar(P, conv, par_ok(), apdl_de(conv[0]))
    assert len(res) == 86
    assert not [f for f in res if f['cumple'] in ('no', 'no evaluado')]
    cuenta = {g: sum(f['_grupo'] == g for f in res) for g in pp.GRUPOS}
    assert cuenta == {'resultante': 12, 'equilibrio': 12, 'equivalencia': 5, 'cambio_u': 1,
                      'cambio_sm': 1, 'cambio_sc': 1, 'lineal': 18, 'eb_u': 12, 'eb_sm': 12,
                      'eb_sc': 12}


def test_resultante_nodal_igual_a_menos_qL_en_las_tres_mallas():
    res = filas('resultante_nodal', pp.verificar(P, conv_ok(), par_ok(), None))
    assert len(res) == 12
    qs = {r['caso']: r['q_N_mm'] for r in conv_ok() + par_ok()}
    for f in res:
        esperado = -qs[f['caso']] * P['L_mm']
        assert float(f['valor']) == pytest.approx(esperado, rel=1e-12)
        assert float(f['referencia']) == pytest.approx(esperado, rel=1e-12)
        assert f['cumple'] == 'si'


def test_equilibrio_detecta_desbalance_mayor_a_0_1_por_ciento():
    par = par_ok()
    par[4]['RBy_N'] *= 0.99          # 0,5 % de desbalance total
    res = pp.verificar(P, conv_ok(), par, None)
    malos = [f['caso'] for f in filas('equilibrio_reacciones', res) if f['cumple'] == 'no']
    assert malos == [par[4]['caso']]
    assert all(float(f['tolerancia']) == 0.1 for f in filas('equilibrio_reacciones', res))


def test_equivalencia_apdl_pymapdl_detecta_diferencia():
    conv = conv_ok()
    apdl = apdl_de(conv[0])
    apdl['UMID'] *= 1 + 1e-3
    res = pp.verificar(P, conv, par_ok(), apdl)
    por_salida = {f['prueba'].split(':')[1]: f['cumple'] for f in filas('equivalencia', res)}
    assert por_salida == {'u_c': 'no', 'RAy': 'si', 'RBy': 'si', 'sx_m': 'si', 'sx_c': 'si'}
    assert 'APDL' in filas('equivalencia', res)[0]['observacion']


def test_sin_caso_apdl_queda_no_evaluado_y_no_se_inventa():
    res = pp.verificar(P, conv_ok(), par_ok(), None)
    eq = filas('equivalencia', res)
    assert len(eq) == 1 and eq[0]['cumple'] == 'no evaluado' and eq[0]['valor'] == ''


def test_cambio_m2_m3_aplica_umbrales_de_la_consigna():
    conv = conv_ok()
    conv[2]['u_c_mm'] *= 1.03                      # 3 % > 2 %
    conv[2]['sx_m_MPa'] *= 1.04                    # 4 % < 5 %
    conv[2]['sx_c_MPa'] *= 1.06                    # 6 % > 5 %
    res = pp.verificar(P, conv, par_ok(), None)
    estados = {f['prueba'].split(':')[1]: f['cumple'] for f in filas('cambio_M2_M3', res)}
    assert estados == {'u_c': 'no', 'sx_m': 'si', 'sx_c': 'no'}
    assert {f['prueba'].split(':')[1]: float(f['tolerancia']) for f in filas('cambio_M2_M3', res)} == \
        {'u_c': 2.0, 'sx_m': 5.0, 'sx_c': 5.0}


def test_escalamiento_lineal_detecta_perturbacion():
    par = par_ok()
    par[0]['u_c_mm'] *= 1 + 1e-3     # P11: q=6,4 y Ec=24000
    res = pp.verificar(P, conv_ok(), par, None)
    malos = [(f['caso'], f['prueba']) for f in filas('escalamiento_lineal_q', res) if f['cumple'] == 'no']
    assert malos == [('P11/P21', 'escalamiento_lineal_q:u_c')]


def test_caso_fallido_se_registra_y_se_excluye():
    conv = conv_ok()
    conv[2] = fila('CONV_M3', 'M3', P['q_N_mm'], P['Ec_MPa'], estado='fallo')
    res = pp.verificar(P, conv, par_ok(), apdl_de(conv[0]))
    fallos = [f for f in res if f['_grupo'] == 'caso_ejecutado']
    assert len(fallos) == 1 and fallos[0]['caso'] == 'CONV_M3' and fallos[0]['cumple'] == 'no'
    assert 'RuntimeError' in fallos[0]['observacion']
    assert not [f for f in res if f['caso'] == 'CONV_M3' and f['_grupo'] != 'caso_ejecutado']
    assert cumples('cambio_M2_M3', res) == {'no evaluado'}
    tabla = pp.tabla_convergencia(P, conv)
    assert [t['malla'] for t in tabla] == ['M1', 'M2']


def test_filas_de_referencia_se_identifican_como_analiticas():
    res = filas('diferencia_EulerBernoulli', pp.verificar(P, conv_ok(), par_ok(), None))
    assert len(res) == 36
    for f in res:
        assert f['cumple'] == 'n/a' and f['tolerancia'] == ''
        assert 'ANALITICA' in f['observacion'] and 'no resultado del motor' in f['observacion']
    f = next(x for x in res if x['caso'] == 'P22' and x['prueba'].endswith(':u_c'))
    assert float(f['referencia']) == pytest.approx(-referencia(P, 8.0, 30000.0)['flecha_mm'])
    assert float(f['valor']) == pytest.approx(-1.025 * referencia(P, 8.0, 30000.0)['flecha_mm'])
    assert '+2.500 %' in f['observacion']


def test_tabla_convergencia_formulas():
    conv = conv_ok()
    t = pp.tabla_convergencia(P, conv)
    assert [x['malla'] for x in t] == ['M1', 'M2', 'M3']
    assert t[0]['d_u_pct'] == '' and t[0]['d_sm_pct'] == ''
    esperado = 100 * abs(conv[2]['u_c_mm'] - conv[1]['u_c_mm']) / abs(conv[2]['u_c_mm'])
    assert t[2]['d_u_pct'] == pytest.approx(esperado)
    assert t[2]['d_sm_pct'] == pytest.approx(0.0, abs=1e-12)
    assert t[1]['dif_EB_u_pct'] == pytest.approx(2.5)
    assert all(x['eR_pct'] == pytest.approx(0.0, abs=1e-9) for x in t)
    assert [x['nelem'] for x in t] == [320, 1280, 5120]


def test_csv_de_verificacion_cumple_el_contrato(tmp_path):
    res = pp.verificar(P, conv_ok(), par_ok(), apdl_de(conv_ok()[0]))
    destino = tmp_path / 'verificacion.csv'
    pp.escribir_csv(destino, pp.CAMPOS_VERIFICACION, res)
    with destino.open(newline='', encoding='utf-8') as f:
        lector = csv.DictReader(f)
        assert lector.fieldnames == ['caso', 'prueba', 'valor', 'referencia', 'tolerancia',
                                     'unidad', 'cumple', 'observacion']
        leidas = list(lector)
    assert len(leidas) == len(res)
    assert all(not k.startswith('_') for k in leidas[0])


def test_tablas_latex_son_validas_y_estrechas():
    conv = conv_ok()
    res = pp.verificar(P, conv, par_ok(), apdl_de(conv[0]))
    tv = pp.tex_verificacion(res)
    tc = pp.tex_convergencia(pp.tabla_convergencia(P, conv))
    for texto in (tv, tc):
        assert texto.count(r'\begin{tabular}') == texto.count(r'\end{tabular}') == 1
        assert r'\toprule' in texto and r'\bottomrule' in texto
        assert 'nan' not in texto.lower() and 'None' not in texto
        assert r'\setlength{\tabcolsep}' in texto
    assert tv.count('cumple') >= 7 and 'NO cumple' not in tv and 'informativo' in tv
    assert tc.count(r' \\') == 4        # cabecera + 3 mallas


def test_tabla_verificacion_marca_incumplimientos():
    par = par_ok()
    par[4]['RBy_N'] *= 0.99
    tv = pp.tex_verificacion(pp.verificar(P, conv_ok(), par, None))
    assert 'NO cumple' in tv and 'no evaluado' in tv


def test_ultima_carpeta_elige_la_mas_reciente(tmp_path):
    for nombre in ('convergencia_20261210_100000_000001', 'convergencia_20261210_130000_000001',
                   'convergencia_20261209_235959_000001', 'parametrico_20261211_000000_000001'):
        (tmp_path / nombre).mkdir()
        (tmp_path / nombre / 'resultados.csv').write_text('x', encoding='utf-8')
    (tmp_path / 'convergencia_20261212_000000_000001').mkdir()      # sin resultados.csv
    assert pp.ultima_carpeta(tmp_path, 'convergencia', 'resultados.csv').name == \
        'convergencia_20261210_130000_000001'
    assert pp.ultima_carpeta(tmp_path, 'apdl', 'resultados_apdl.json') is None


def _escribir_corrida(carpeta, filas_):
    carpeta.mkdir(parents=True)
    with (carpeta / 'resultados.csv').open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(filas_)


def test_main_de_punta_a_punta_sin_figuras(tmp_path):
    conv = conv_ok()
    sal = tmp_path / 'salidas'
    _escribir_corrida(sal / 'convergencia_20261210_124405_130666', conv)
    _escribir_corrida(sal / 'parametrico_20261210_130239_916575', par_ok())
    (sal / 'apdl_20261210_123445_675962').mkdir()
    (sal / 'apdl_20261210_123445_675962' / 'resultados_apdl.json').write_text(
        json.dumps(apdl_de(conv[0])), encoding='utf-8')
    pp.main(['--salidas', str(sal), '--informe', str(tmp_path / 'informe'), '--sin-figuras'])
    assert (sal / 'verificacion.csv').is_file() and (sal / 'tabla_convergencia.csv').is_file()
    assert (tmp_path / 'informe' / 'tabla_verificacion.tex').is_file()
    assert (tmp_path / 'informe' / 'tabla_convergencia.tex').is_file()
    fuentes = json.loads((sal / 'postproceso_fuentes.json').read_text(encoding='utf-8'))
    assert fuentes['casos_ok'] == 12 and fuentes['casos_fallo'] == 0
    assert fuentes['malla_parametrico'] == ['M2']
    with (sal / 'verificacion.csv').open(newline='', encoding='utf-8') as f:
        assert not [r for r in csv.DictReader(f) if r['cumple'] in ('no', 'no evaluado')]


def test_main_sin_resultados_da_mensaje_claro(tmp_path):
    with pytest.raises(SystemExit) as exc:
        pp.main(['--salidas', str(tmp_path), '--informe', str(tmp_path), '--sin-figuras'])
    assert 'estudio.py' in str(exc.value)


def test_figuras_se_generan_en_pdf_y_png(tmp_path):
    pytest.importorskip('matplotlib')
    pp.figura_convergencia(P, conv_ok(), tmp_path / 'convergencia')
    pp.figura_sensibilidad(P, par_ok(), tmp_path / 'sensibilidad')
    for nombre in ('convergencia', 'sensibilidad'):
        for ext in ('.pdf', '.png'):
            assert (tmp_path / (nombre + ext)).stat().st_size > 5000


def test_figuras_rechazan_datos_insuficientes(tmp_path):
    pytest.importorskip('matplotlib')
    with pytest.raises(ValueError):
        pp.figura_convergencia(P, conv_ok()[:1], tmp_path / 'c')
    with pytest.raises(ValueError):
        pp.figura_sensibilidad(P, par_ok()[:1], tmp_path / 's')


def test_etiquetas_de_ejes_coinciden_con_el_valor_de_las_marcas():
    """Regresion: con marcas cada 2,5 no se deben redondear a enteros ('-2' por '-2,5')."""
    plt = pytest.importorskip('matplotlib.pyplot')
    from matplotlib.ticker import MultipleLocator
    fig, ax = plt.subplots()
    ax.plot([0, 1], [-6.0, 3.0])
    ax.yaxis.set_major_locator(MultipleLocator(2.5))
    pp._formato_coma(ax.yaxis)
    pp._comprobar_etiquetas(fig)                       # no debe fallar
    textos = [m.label1.get_text() for m in ax.yaxis.get_major_ticks()
              if ax.get_ylim()[0] <= m.get_loc() <= ax.get_ylim()[1]]
    assert '\u22122,5' in textos and '0,0' in textos and '2,5' in textos
    # una etiqueta mal redondeada debe ser detectada
    from matplotlib.ticker import FuncFormatter
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f'{v:.0f}'))
    with pytest.raises(ValueError):
        pp._comprobar_etiquetas(fig)
    plt.close(fig)

