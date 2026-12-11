"""Postproceso reproducible del Hito 3.

Regenera, solo desde los archivos de salidas/, la verificacion, la tabla de
convergencia y las dos figuras del informe. No contiene cifras pegadas a mano:
cada numero sale de un resultados.csv (PyMAPDL), del JSON del caso APDL o de la
referencia analitica de src/referencia.py.

Uso, desde la raiz del proyecto:
    python src/postproceso.py
    python src/postproceso.py --convergencia salidas/convergencia_X \
        --parametrico salidas/parametrico_Y --apdl salidas/apdl_Z

Sin argumentos usa la carpeta mas reciente de cada tipo (los nombres llevan la
marca de tiempo). Los casos con estado distinto de 'ok' se registran en
verificacion.csv, pero se excluyen de tablas, figuras y comparaciones.

Salidas:
    salidas/verificacion.csv              caso,prueba,valor,referencia,tolerancia,unidad,cumple,observacion
    salidas/tabla_convergencia.csv        tabla de las tres mallas
    salidas/postproceso_fuentes.json      carpetas de entrada y tolerancias usadas
    informe/tabla_convergencia.tex        tabular para el informe
    informe/tabla_verificacion.tex        resumen por prueba para el informe
    informe/figures/convergencia.{pdf,png}
    informe/figures/sensibilidad.{pdf,png}
"""
import argparse
import csv
import json
import sys
from pathlib import Path

from malla_2d import crear_malla, fuerzas_superiores
from referencia import referencia

ROOT = Path(__file__).resolve().parents[1]

# Umbrales de la consigna.
TOL_EQUILIBRIO_PCT = 0.1
TOL_CAMBIO_U_PCT = 2.0
TOL_CAMBIO_SX_PCT = 5.0
# Criterios propios del equipo (justificar en el informe).
TOL_EQUIVALENCIA_REL = 1e-6   # APDL vs PyMAPDL: mismo solver y mismas entradas
TOL_LINEAL_REL = 1e-6         # escalamiento lineal: ruido numerico del solver
TOL_RESULTANTE_REL = 1e-9     # suma de fuerzas nodales: aritmetica de doble precision

CAMPOS_VERIFICACION = ['caso', 'prueba', 'valor', 'referencia', 'tolerancia',
                       'unidad', 'cumple', 'observacion']
CAMPOS_NUM = ['q_N_mm', 'Ec_MPa', 'u_c_mm', 'RAy_N', 'RBy_N', 'sx_m_MPa', 'sx_c_MPa']
CAMPOS_ENT = ['nx', 'nym', 'nyc']
SALIDAS_MOTOR = ['u_c_mm', 'RAy_N', 'RBy_N', 'sx_m_MPa', 'sx_c_MPa']
APDL_A_CSV = {'UMID': 'u_c_mm', 'RAY': 'RAy_N', 'RBY': 'RBy_N',
              'SXM': 'sx_m_MPa', 'SXC': 'sx_c_MPa'}
UNIDAD = {'u_c_mm': 'mm', 'RAy_N': 'N', 'RBy_N': 'N', 'sx_m_MPa': 'MPa', 'sx_c_MPa': 'MPa'}
NOMBRE = {'u_c_mm': 'u_c', 'RAy_N': 'RAy', 'RBy_N': 'RBy',
          'sx_m_MPa': 'sx_m', 'sx_c_MPa': 'sx_c'}

# Grupos para el resumen del informe: clave -> (etiqueta LaTeX, tipo de medida)
GRUPOS = {
    'resultante': (r'Resultante nodal $=-qL$', 'sci'),
    'equilibrio': (r'Equilibrio $|R_A+R_B-qL|/qL$', 'pct'),
    'equivalencia': (r'APDL vs PyMAPDL, M1 (5 salidas)', 'sci'),
    'cambio_u': (r'Cambio M2$\to$M3, $|u_c|$', 'pct'),
    'cambio_sm': (r'Cambio M2$\to$M3, $\sigma_x$ madera', 'pct'),
    'cambio_sc': (r'Cambio M2$\to$M3, $\sigma_x$ hormig\'on', 'pct'),
    'lineal': (r'Escalamiento lineal con $q$ ($u_c$, $\sigma_x$)', 'sci'),
    'eb_u': (r'Dif. con Euler--Bernoulli, $u_c$', 'info'),
    'eb_sm': (r'Dif. con Euler--Bernoulli, $\sigma_x$ madera', 'info'),
    'eb_sc': (r'Dif. con Euler--Bernoulli, $\sigma_x$ hormig\'on', 'info'),
}

# Paleta categorica de referencia (slots 1-3; validan todos los pares).
COLORES = ['#257de0', '#f47230', '#00b894']
TEXTO, TEXTO2, REJILLA = '#191919', '#666666', '#e5e5e5'


# ---------------------------------------------------------------- lectura
def ultima_carpeta(salidas, prefijo, archivo):
    """Carpeta mas reciente salidas/<prefijo>_*/ que contiene `archivo`."""
    candidatas = sorted(d for d in Path(salidas).glob(prefijo + '_*')
                        if d.is_dir() and (d / archivo).is_file())
    return candidatas[-1] if candidatas else None


def cargar_resultados(path):
    """Lee un resultados.csv; convierte a numero solo las filas con estado ok."""
    filas = []
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            r = dict(r)
            for k in ('q_N_mm', 'Ec_MPa'):
                r[k] = float(r[k])
            for k in CAMPOS_ENT:
                r[k] = int(r[k])
            if r['estado'] == 'ok':
                for k in CAMPOS_NUM:
                    r[k] = float(r[k])
                for k in ('nelem', 'nnodos'):
                    r[k] = int(r[k])
            filas.append(r)
    return filas


def cargar_apdl(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


# ---------------------------------------------------------- verificaciones
def _g(x):
    return f'{x:.10g}'


def _rel(a, ref):
    return abs(a - ref) / abs(ref) if ref != 0 else abs(a - ref)


def _si_no(cond):
    return 'si' if cond else 'no'


def _fila(caso, prueba, valor, referencia_, tol, unidad, cumple, obs, grupo, medida=None):
    return {
        'caso': caso, 'prueba': prueba,
        'valor': '' if valor is None else _g(valor),
        'referencia': '' if referencia_ is None else _g(referencia_),
        'tolerancia': '' if tol is None else _g(tol),
        'unidad': unidad, 'cumple': cumple, 'observacion': obs,
        '_grupo': grupo, '_medida': medida,
    }


def valores_eb(p, q, Ec):
    """Referencia Euler-Bernoulli en las mismas convenciones de signo del motor."""
    ref = referencia(p, q, Ec)
    return {'u_c_mm': -ref['flecha_mm'], 'sx_m_MPa': ref['sx_m_MPa'],
            'sx_c_MPa': ref['sx_c_MPa']}


def dif_magnitud_pct(valor, ref):
    """Diferencia de magnitud respecto de la referencia, en %: >0 si el motor da mas."""
    return 100.0 * (abs(valor) - abs(ref)) / abs(ref)


def verificar(p, conv, par, apdl):
    """Devuelve la lista de filas de verificacion (con claves internas '_...')."""
    L = p['L_mm']
    filas = []
    todos = list(conv) + list(par)
    for r in todos:
        if r['estado'] != 'ok':
            filas.append(_fila(
                r['caso'], 'caso_ejecutado', None, None, None, '', 'no',
                f"estado={r['estado']}: {r['error']}. Excluido de tablas, figuras y conclusiones",
                'caso_ejecutado'))
    ok = [r for r in todos if r['estado'] == 'ok']

    # 1) Resultante nodal y equilibrio de reacciones, caso por caso.
    for r in ok:
        q = r['q_N_mm']
        qL = q * L
        malla = crear_malla(r['nx'], r['nym'], r['nyc'], L, p['hm_mm'], p['hc_mm'])
        fy = float(sum(f for _, f in fuerzas_superiores(malla, q)))
        d = _rel(fy, -qL)
        filas.append(_fila(
            r['caso'], 'resultante_nodal', fy, -qL, TOL_RESULTANTE_REL, 'N',
            _si_no(d <= TOL_RESULTANTE_REL),
            'Referencia analitica -q*L. La suma se calcula con las fuerzas que se envian '
            f"al motor (fuerzas_superiores, malla {r['malla']}); no se lee del motor. Tolerancia relativa; dif. relativa = {d:.2e}",
            'resultante', d))
        suma = r['RAy_N'] + r['RBy_N']
        eR = 100.0 * abs(suma - qL) / qL
        filas.append(_fila(
            r['caso'], 'equilibrio_reacciones', eR, 0.0, TOL_EQUILIBRIO_PCT, '%',
            _si_no(eR <= TOL_EQUILIBRIO_PCT),
            f'|RAy+RBy-q*L|/(q*L): RAy+RBy = {suma:.6f} N frente a q*L = {qL:.6f} N '
            '(q*L es referencia analitica); umbral de la consigna',
            'equilibrio', eR))

    # 2) Equivalencia APDL vs PyMAPDL en M1 con las mismas entradas.
    m1 = next((r for r in conv if r['malla'] == 'M1' and r['estado'] == 'ok'), None)
    if apdl is None or m1 is None:
        faltan = 'caso APDL (salidas/apdl_*/resultados_apdl.json)' if apdl is None else 'caso M1 de PyMAPDL'
        filas.append(_fila('CONV_M1', 'equivalencia_APDL_PyMAPDL_M1', None, None,
                           TOL_EQUIVALENCIA_REL, '', 'no evaluado',
                           f'Falta {faltan}; ejecute python src/ejecutar_apdl_base.py y la fase convergencia',
                           'equivalencia'))
    else:
        for clave, campo in APDL_A_CSV.items():
            a, b = float(apdl[clave]), m1[campo]
            d = _rel(b, a)
            filas.append(_fila(
                'CONV_M1', f'equivalencia_APDL_PyMAPDL_M1:{NOMBRE[campo]}', b, a,
                TOL_EQUIVALENCIA_REL, UNIDAD[campo], _si_no(d <= TOL_EQUIVALENCIA_REL),
                'Referencia = resultado APDL (motor, no analitico), con las entradas de modelo.json; '
                f'tolerancia relativa; dif. relativa = {d:.3e}; criterio propio del equipo',
                'equivalencia', d))

    # 3) Cambio entre M2 y M3 en los puntos de consulta.
    por_malla = {r['malla']: r for r in conv if r['estado'] == 'ok'}
    m2, m3 = por_malla.get('M2'), por_malla.get('M3')
    for campo, tol, grupo in (('u_c_mm', TOL_CAMBIO_U_PCT, 'cambio_u'),
                              ('sx_m_MPa', TOL_CAMBIO_SX_PCT, 'cambio_sm'),
                              ('sx_c_MPa', TOL_CAMBIO_SX_PCT, 'cambio_sc')):
        prueba = f'cambio_M2_M3:{NOMBRE[campo]}'
        if m2 is None or m3 is None:
            filas.append(_fila('CONV_M2/CONV_M3', prueba, None, None, tol, '%', 'no evaluado',
                               'Falta M2 o M3 con estado ok', grupo))
            continue
        d = 100.0 * abs(m3[campo] - m2[campo]) / abs(m3[campo])
        filas.append(_fila(
            'CONV_M2/CONV_M3', prueba, d, 0.0, tol, '%', _si_no(d <= tol),
            f'|Q3-Q2|/|Q3| con Q2 = {m2[campo]:.6g} y Q3 = {m3[campo]:.6g} {UNIDAD[campo]}; '
            'umbral de la consigna', grupo, d))

    # 4) Escalamiento lineal con q a Ec fijo.
    q_ref = p['q_N_mm']
    ok_par = [r for r in par if r['estado'] == 'ok']
    for Ec in sorted({r['Ec_MPa'] for r in ok_par}):
        grupo_ec = [r for r in ok_par if r['Ec_MPa'] == Ec]
        base = next((r for r in grupo_ec if r['q_N_mm'] == q_ref), None)
        if base is None:
            filas.append(_fila('Ec=' + _g(Ec), 'escalamiento_lineal_q', None, None, TOL_LINEAL_REL,
                               '', 'no evaluado', f'Falta el caso con q = {q_ref} N/mm', 'lineal'))
            continue
        for r in sorted(grupo_ec, key=lambda x: x['q_N_mm']):
            if r is base:
                continue
            k = r['q_N_mm'] / q_ref
            for campo in ('u_c_mm', 'sx_m_MPa', 'sx_c_MPa'):
                razon = r[campo] / base[campo]
                d = _rel(razon, k)
                filas.append(_fila(
                    f"{r['caso']}/{base['caso']}", f'escalamiento_lineal_q:{NOMBRE[campo]}',
                    razon, k, TOL_LINEAL_REL, '-', _si_no(d <= TOL_LINEAL_REL),
                    f"Ec = {_g(Ec)} MPa; razon Q(q={_g(r['q_N_mm'])})/Q(q={_g(q_ref)}) frente a q/q_ref "
                    '(referencia analitica por linealidad); tolerancia relativa; criterio propio', 'lineal', d))

    # 5) Diferencia con Euler-Bernoulli (informativa).
    for r in ok:
        eb = valores_eb(p, r['q_N_mm'], r['Ec_MPa'])
        for campo, grupo in (('u_c_mm', 'eb_u'), ('sx_m_MPa', 'eb_sm'), ('sx_c_MPa', 'eb_sc')):
            dif = dif_magnitud_pct(r[campo], eb[campo])
            filas.append(_fila(
                r['caso'], f'diferencia_EulerBernoulli:{NOMBRE[campo]}', r[campo], eb[campo],
                None, UNIDAD[campo], 'n/a',
                'Referencia ANALITICA (Euler-Bernoulli, viga 1D), no resultado del motor. '
                f'Dif. de magnitud = {dif:+.3f} % (positiva: el motor da mayor magnitud). '
                'Informativa: viga 1D y continuo 2D no son la misma idealizacion', grupo, dif))
    return filas


# ------------------------------------------------------------ convergencia
def tabla_convergencia(p, conv):
    """Una fila por malla con estado ok, ordenada por numero de elementos."""
    ok = sorted((r for r in conv if r['estado'] == 'ok'), key=lambda r: r['nelem'])
    filas, ant = [], None
    for r in ok:
        qL = r['q_N_mm'] * p['L_mm']
        eb = valores_eb(p, r['q_N_mm'], r['Ec_MPa'])
        fila = {k: r[k] for k in ('malla', 'nx', 'nym', 'nyc', 'nelem', 'nnodos')}
        for k in SALIDAS_MOTOR:
            fila[k] = r[k]
        fila['eR_pct'] = 100.0 * abs(r['RAy_N'] + r['RBy_N'] - qL) / qL
        for campo, nom in (('u_c_mm', 'd_u_pct'), ('sx_m_MPa', 'd_sm_pct'), ('sx_c_MPa', 'd_sc_pct')):
            fila[nom] = '' if ant is None else 100.0 * abs(r[campo] - ant[campo]) / abs(r[campo])
        for campo, nom in (('u_c_mm', 'dif_EB_u_pct'), ('sx_m_MPa', 'dif_EB_sm_pct'),
                           ('sx_c_MPa', 'dif_EB_sc_pct')):
            fila[nom] = dif_magnitud_pct(r[campo], eb[campo])
        filas.append(fila)
        ant = r
    return filas


CAMPOS_CONVERGENCIA = ['malla', 'nx', 'nym', 'nyc', 'nelem', 'nnodos'] + SALIDAS_MOTOR + [
    'eR_pct', 'd_u_pct', 'd_sm_pct', 'd_sc_pct',
    'dif_EB_u_pct', 'dif_EB_sm_pct', 'dif_EB_sc_pct']


# --------------------------------------------------------------- escritura
def escribir_csv(path, campos, filas):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=campos, extrasaction='ignore')
        w.writeheader()
        for fila in filas:
            w.writerow({k: (_g(v) if isinstance(v, float) else v) for k, v in fila.items()})


def _coma(x, dec):
    """Numero con coma decimal, en modo matematico."""
    return '$' + f'{x:.{dec}f}'.replace('.', '{,}') + '$'


def _sci(x):
    if x == 0:
        return '$0$'
    m, e = f'{x:.1e}'.split('e')
    return '$' + m.replace('.', '{,}') + r'\times10^{' + str(int(e)) + '}$'


def tex_convergencia(filas):
    cab = (r'Malla & Elem. & $u_c$ (mm) & $\sigma_{x,m}$ (MPa) & $\sigma_{x,c}$ (MPa) '
           r'& $\Delta u_c$ (\%) & $\Delta\sigma_{x,m}$ (\%) & $\Delta\sigma_{x,c}$ (\%) & $e_R$ (\%) \\')
    out = [r'\begingroup\small\setlength{\tabcolsep}{3.5pt}', r'\begin{tabular}{lrrrrrrrr}',
           r'\toprule', cab, r'\midrule']
    for f in filas:
        delta = [r'---' if f[k] == '' else _coma(f[k], 3) for k in ('d_u_pct', 'd_sm_pct', 'd_sc_pct')]
        out.append(' & '.join([f['malla'], str(f['nelem']), _coma(f['u_c_mm'], 4),
                               _coma(f['sx_m_MPa'], 4), _coma(f['sx_c_MPa'], 4)] + delta
                              + [_sci(f['eR_pct'])]) + r' \\')
    out += [r'\bottomrule', r'\end{tabular}', r'\endgroup']
    return '\n'.join(out) + '\n'


def tex_verificacion(filas):
    """Resumen por grupo: peor medida frente a la tolerancia."""
    orden = [g for g in GRUPOS if any(f['_grupo'] == g for f in filas)]
    out = [r'\begingroup\small\setlength{\tabcolsep}{3.5pt}', r'\begin{tabular}{lrrrl}', r'\toprule',
           r'Verificaci\'on & Casos & Peor medida & Tolerancia & Resultado \\', r'\midrule']
    for g in orden:
        fs = [f for f in filas if f['_grupo'] == g]
        etiqueta, tipo = GRUPOS[g]
        evaluados = [f for f in fs if f['_medida'] is not None]
        if not evaluados:
            out.append(f'{etiqueta} & 0 & --- & --- & no evaluado \\\\')
            continue
        medidas = [f['_medida'] for f in evaluados]
        if tipo == 'info':
            peor = f'${min(medidas):+.2f}$ a ${max(medidas):+.2f}$ \\%'.replace('.', '{,}')
            tol, res = '---', 'informativo'
        else:
            mx = max(medidas)
            tol_v = float(evaluados[0]['tolerancia'])
            if tipo == 'pct':
                peor = (_sci(mx) if mx < 1e-2 else _coma(mx, 3)) + r' \%'
                tol = _coma(tol_v, 1) + r' \%'
            else:
                peor, tol = _sci(mx), _sci(tol_v)
            res = 'cumple' if all(f['cumple'] == 'si' for f in evaluados) else 'NO cumple'
        out.append(f'{etiqueta} & {len(evaluados)} & {peor} & {tol} & {res} \\\\')
    out += [r'\bottomrule', r'\end{tabular}', r'\endgroup']
    return '\n'.join(out) + '\n'


# ----------------------------------------------------------------- figuras
def _estilo():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        'font.size': 8, 'axes.titlesize': 8.5, 'axes.labelsize': 8,
        'xtick.labelsize': 7.5, 'ytick.labelsize': 7.5, 'legend.fontsize': 7.5,
        'axes.edgecolor': '#9c9c9c', 'axes.linewidth': 0.6,
        'axes.spines.top': False, 'axes.spines.right': False,
        'axes.grid': True, 'grid.color': REJILLA, 'grid.linewidth': 0.5,
        'axes.axisbelow': True, 'text.color': TEXTO, 'axes.labelcolor': TEXTO2,
        'xtick.color': TEXTO2, 'ytick.color': TEXTO2, 'pdf.fonttype': 42,
        'axes.unicode_minus': True})
    return plt


def _formato_coma(eje):
    """Etiquetas con coma decimal y signo menos tipografico.

    Los decimales se eligen para representar exactamente todas las marcas del eje:
    con marcas cada 2,5 se usa un decimal, no cero.
    """
    from matplotlib.ticker import FuncFormatter

    def formato(v, _):
        marcas = eje.get_majorticklocs()
        dec = next((d for d in range(6)
                    if all(abs(round(t, d) - t) <= 1e-9 * max(1.0, abs(t)) for t in marcas)), 5)
        return f'{v:.{dec}f}'.replace('.', ',').replace('-', '\u2212')

    eje.set_major_formatter(FuncFormatter(formato))


def _comprobar_etiquetas(fig):
    """Falla si alguna etiqueta numerica de un eje y no coincide con el valor de su marca."""
    fig.canvas.draw()
    for ax in fig.axes:
        eje = ax.yaxis
        lo, hi = sorted(eje.get_view_interval())
        for marca in eje.get_major_ticks():
            v = marca.get_loc()
            if not lo - 1e-9 <= v <= hi + 1e-9:
                continue
            texto = marca.label1.get_text().replace('\u2212', '-').replace(',', '.')
            try:
                leido = float(texto)
            except ValueError:
                continue
            if abs(leido - v) > 1e-6 * max(1.0, abs(v)):
                raise ValueError(f'Etiqueta de eje incorrecta: marca {v:g} rotulada {texto}')


def _guardar(fig, base):
    base = Path(base)
    base.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(base.with_suffix('.pdf'))
    fig.savefig(base.with_suffix('.png'), dpi=200)


def figura_convergencia(p, conv, base):
    plt = _estilo()
    ok = sorted((r for r in conv if r['estado'] == 'ok'), key=lambda r: r['nelem'])
    if len(ok) < 2:
        raise ValueError('Se necesitan al menos dos mallas con estado ok para la convergencia')
    x = [r['nelem'] for r in ok]
    etiquetas = [f"{r['malla']}\n{r['nelem']}" for r in ok]
    eb = valores_eb(p, ok[0]['q_N_mm'], ok[0]['Ec_MPa'])
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.4, 2.1))

    a.plot(x, [abs(r['u_c_mm']) for r in ok], color=COLORES[0], marker='o', ms=5, lw=1.5,
           label='MAPDL (PyMAPDL)')
    a.axhline(abs(eb['u_c_mm']), color=TEXTO2, ls='--', lw=1.0, label='Euler–Bernoulli (analítica)')
    a.set_title('(a) Flecha en el centro')
    a.set_ylabel('$|u_c|$ (mm)')
    a.legend(frameon=False, loc='center right')

    ref = ok[-1]
    series = (('u_c_mm', '$|u_c|$', COLORES[0], 'o'),
              ('sx_m_MPa', '$\\sigma_x$ madera', COLORES[1], 's'),
              ('sx_c_MPa', '$\\sigma_x$ hormigón', COLORES[2], '^'))
    for campo, nombre, color, marca in series:
        hueco = campo == 'sx_m_MPa'  # madera y hormigon casi coinciden: marcador hueco y mayor
        b.plot(x, [100.0 * (abs(r[campo]) - abs(ref[campo])) / abs(ref[campo]) for r in ok],
               color=color, marker=marca, ms=8 if hueco else 4.5, lw=1.5, label=nombre,
               mfc='white' if hueco else color, mew=1.3 if hueco else 1.0)
    b.axhline(0, color=TEXTO2, lw=0.8)
    b.set_title(f"(b) Diferencia respecto de {ref['malla']}")
    b.set_ylabel('Diferencia de magnitud (%)')
    b.legend(frameon=False, loc='lower right')

    for ax in (a, b):
        ax.set_xscale('log', base=2)
        ax.set_xticks(x)
        ax.set_xticklabels(etiquetas)
        ax.minorticks_off()
        ax.set_xlabel('Malla y número de elementos')
    _formato_coma(a.yaxis)
    _formato_coma(b.yaxis)
    fig.tight_layout()
    _comprobar_etiquetas(fig)
    _guardar(fig, base)
    plt.close(fig)


def figura_sensibilidad(p, par, base):
    from matplotlib.lines import Line2D
    plt = _estilo()
    ok = [r for r in par if r['estado'] == 'ok']
    qs = sorted({r['q_N_mm'] for r in ok})
    ecs = sorted({r['Ec_MPa'] for r in ok})
    if len(qs) < 2 or len(ecs) < 2:
        raise ValueError('Se necesitan al menos dos valores de q y de Ec con estado ok')
    if len(qs) > len(COLORES):
        raise ValueError('Mas valores de q que colores validados; use paneles separados')
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.4, 2.5))
    for i, q in enumerate(qs):
        rr = sorted((r for r in ok if r['q_N_mm'] == q), key=lambda r: r['Ec_MPa'])
        x = [r['Ec_MPa'] for r in rr]
        a.plot(x, [abs(r['u_c_mm']) for r in rr], color=COLORES[i], marker='o', ms=5, lw=1.5)
        a.plot(x, [-valores_eb(p, q, e)['u_c_mm'] for e in x], color=COLORES[i], ls='--', lw=1.0)
        b.plot(x, [r['sx_m_MPa'] for r in rr], color=COLORES[i], marker='o', ms=5, lw=1.5)
        b.plot(x, [r['sx_c_MPa'] for r in rr], color=COLORES[i], marker='s', ms=5, lw=1.5,
               mfc='white', mew=1.2)
    b.axhline(0, color=TEXTO2, lw=0.8)
    a.set_title('(a) Flecha en el centro')
    a.set_ylabel('$|u_c|$ (mm)')
    b.set_title('(b) Tensión normal $\\sigma_x$')
    b.set_ylabel('$\\sigma_x$ (MPa)')
    for ax in (a, b):
        ax.set_xlabel('$E_c$ (MPa)')
        ax.set_xticks(ecs)
        ax.set_xlim(ecs[0] - 0.12 * (ecs[-1] - ecs[0]), ecs[-1] + 0.12 * (ecs[-1] - ecs[0]))
        ax.set_xticklabels([f'{int(e)}' for e in ecs])
    _formato_coma(a.yaxis)
    _formato_coma(b.yaxis)
    sm = [r['sx_m_MPa'] for r in ok]
    sc = [r['sx_c_MPa'] for r in ok]
    amplitud = max(sm) - min(sc)
    b.set_ylim(min(sc) - 0.20 * amplitud, max(sm) + 0.20 * amplitud)
    xt = ecs[0] - 0.10 * (ecs[-1] - ecs[0])
    b.text(xt, max(sm) + 0.06 * amplitud, 'madera, $y=150$ mm', va='bottom', color=TEXTO2, fontsize=7.5)
    b.text(xt, min(sc) - 0.06 * amplitud, 'hormigón, $y=350$ mm', va='top', color=TEXTO2, fontsize=7.5)
    q_manijas = [Line2D([], [], color=COLORES[i], lw=1.5, marker='o', ms=5,
                        label=f"$q$ = {_g(q).replace('.', ',')} N/mm") for i, q in enumerate(qs)]
    otras = [Line2D([], [], color=TEXTO2, lw=1.5, marker='o', ms=5, label='MAPDL, madera'),
             Line2D([], [], color=TEXTO2, lw=1.5, marker='s', ms=5, mfc='white', mew=1.2,
                    label='MAPDL, hormigón'),
             Line2D([], [], color=TEXTO2, lw=1.0, ls='--',
                    label='Euler–Bernoulli (analítica), panel (a)')]
    # matplotlib llena por columnas: la fila 1 queda con los q y la fila 2 con las convenciones
    manijas = [h for pareja in zip(q_manijas, otras) for h in pareja]
    fig.legend(handles=manijas, loc='lower center', ncol=3, frameon=False, columnspacing=1.4)
    fig.tight_layout(rect=[0, 0.17, 1, 1])
    _comprobar_etiquetas(fig)
    _guardar(fig, base)
    plt.close(fig)


# -------------------------------------------------------------------- main
def _rel_a_root(path):
    try:
        return Path(path).resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return str(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--salidas', default=str(ROOT / 'salidas'))
    ap.add_argument('--convergencia', help='carpeta convergencia_* (por defecto, la mas reciente)')
    ap.add_argument('--parametrico', help='carpeta parametrico_* (por defecto, la mas reciente)')
    ap.add_argument('--apdl', help='carpeta apdl_* (por defecto, la mas reciente)')
    ap.add_argument('--informe', default=str(ROOT / 'informe'))
    ap.add_argument('--sin-figuras', action='store_true')
    args = ap.parse_args(argv)

    salidas = Path(args.salidas)
    d_conv = Path(args.convergencia) if args.convergencia else ultima_carpeta(salidas, 'convergencia', 'resultados.csv')
    d_par = Path(args.parametrico) if args.parametrico else ultima_carpeta(salidas, 'parametrico', 'resultados.csv')
    d_apdl = Path(args.apdl) if args.apdl else ultima_carpeta(salidas, 'apdl', 'resultados_apdl.json')
    if d_conv is None or d_par is None:
        faltan = [n for n, d in (('convergencia', d_conv), ('parametrico', d_par)) if d is None]
        sys.exit('Faltan resultados en ' + str(salidas) + ': ' + ', '.join(faltan)
                 + '. Ejecute python src/estudio.py --fase convergencia / --fase parametrico --malla M2')
    p = json.loads((ROOT / 'datos/modelo.json').read_text(encoding='utf-8'))
    conv = cargar_resultados(d_conv / 'resultados.csv')
    par = cargar_resultados(d_par / 'resultados.csv')
    apdl = cargar_apdl(d_apdl / 'resultados_apdl.json') if d_apdl else None

    filas = verificar(p, conv, par, apdl)
    escribir_csv(salidas / 'verificacion.csv', CAMPOS_VERIFICACION, filas)
    conv_tab = tabla_convergencia(p, conv)
    escribir_csv(salidas / 'tabla_convergencia.csv', CAMPOS_CONVERGENCIA, conv_tab)
    informe = Path(args.informe)
    informe.mkdir(parents=True, exist_ok=True)
    (informe / 'tabla_convergencia.tex').write_text(tex_convergencia(conv_tab), encoding='utf-8')
    (informe / 'tabla_verificacion.tex').write_text(tex_verificacion(filas), encoding='utf-8')
    if not args.sin_figuras:
        figura_convergencia(p, conv, informe / 'figures' / 'convergencia')
        figura_sensibilidad(p, par, informe / 'figures' / 'sensibilidad')

    mallas_par = sorted({r['malla'] for r in par})
    fuentes = {
        'convergencia': _rel_a_root(d_conv), 'parametrico': _rel_a_root(d_par),
        'apdl': _rel_a_root(d_apdl) if d_apdl else None, 'malla_parametrico': mallas_par,
        'casos_ok': sum(r['estado'] == 'ok' for r in conv + par),
        'casos_fallo': sum(r['estado'] != 'ok' for r in conv + par),
        'tolerancias': {
            'equilibrio_pct': TOL_EQUILIBRIO_PCT, 'cambio_u_pct': TOL_CAMBIO_U_PCT,
            'cambio_sx_pct': TOL_CAMBIO_SX_PCT, 'equivalencia_rel': TOL_EQUIVALENCIA_REL,
            'lineal_rel': TOL_LINEAL_REL, 'resultante_rel': TOL_RESULTANTE_REL}}
    (salidas / 'postproceso_fuentes.json').write_text(
        json.dumps(fuentes, indent=2, ensure_ascii=False), encoding='utf-8')

    print('Convergencia :', fuentes['convergencia'])
    print('Parametrico  :', fuentes['parametrico'], '(malla', ', '.join(mallas_par) + ')')
    print('APDL         :', fuentes['apdl'] or 'no encontrado')
    print('verificacion.csv:', len(filas), 'filas')
    for g in GRUPOS:
        fs = [f for f in filas if f['_grupo'] == g]
        if fs:
            n_no = sum(f['cumple'] == 'no' for f in fs)
            n_ne = sum(f['cumple'] == 'no evaluado' for f in fs)
            print(f'  {g:13s} filas={len(fs):3d}  no cumple={n_no}  no evaluado={n_ne}')
    n_fallo = sum(f['_grupo'] == 'caso_ejecutado' for f in filas)
    if n_fallo:
        print('ATENCION:', n_fallo, 'caso(s) con estado fallo: ver verificacion.csv')


if __name__ == '__main__':
    main()
