"""Pruebas de la referencia Euler-Bernoulli (src/referencia.py).

Comprueban la propia referencia analitica, no el modelo del solver.
Valores base calculados a mano (N, mm, MPa), con q=8 N/mm y Ec=30000 MPa:
  ybar = 250 mm;  D = 1.7e13 N*mm2;  flecha = 5qL^4/(384D) = 3.8297 mm
  M = qL^2/8 = 2.5e7 N*mm;  sx_m = +1.4706 MPa;  sx_c = -4.4118 MPa
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import numpy as np
import pytest
from referencia import referencia, seccion

ROOT = Path(__file__).resolve().parents[1]
P = json.loads((ROOT / 'datos/modelo.json').read_text())


def test_seccion_base_a_mano():
    ybar, D = seccion(P, 30000.0)
    assert ybar == pytest.approx(250.0, rel=1e-12)
    assert D == pytest.approx(1.7e13, rel=1e-12)


def test_respuesta_base_a_mano():
    r = referencia(P, 8.0, 30000.0)
    assert r['RAy_N'] == pytest.approx(20000.0)
    assert r['RBy_N'] == pytest.approx(20000.0)
    assert r['flecha_mm'] == pytest.approx(3.8297, abs=1e-3)
    assert r['sx_m_MPa'] == pytest.approx(25.0e6 * 10000.0 * 100.0 / 1.7e13, rel=1e-12)
    assert r['sx_c_MPa'] == pytest.approx(-25.0e6 * 30000.0 * 100.0 / 1.7e13, rel=1e-12)
    assert r['sx_m_MPa'] > 0 > r['sx_c_MPa']        # traccion abajo, compresion arriba


@pytest.mark.parametrize('Ec', [24000.0, 30000.0, 36000.0])
def test_D_coincide_con_formula_cerrada_de_dos_capas(Ec):
    # D = EI_m + EI_c + (EA_m*EA_c/(EA_m+EA_c)) * d^2, d = distancia entre centroides
    b, hm, hc, Em = P['b_mm'], P['hm_mm'], P['hc_mm'], P['Em_MPa']
    eam, eac = Em * b * hm, Ec * b * hc
    d = (hm + hc / 2) - hm / 2
    esperado = Em * b * hm ** 3 / 12 + Ec * b * hc ** 3 / 12 + eam * eac / (eam + eac) * d ** 2
    assert seccion(P, Ec)[1] == pytest.approx(esperado, rel=1e-12)


def test_limite_homogeneo():
    # Con Ec=Em la seccion es un rectangulo b x (hm+hc): ybar=h/2, D=E*b*h^3/12
    q = dict(P)
    h = q['hm_mm'] + q['hc_mm']
    ybar, D = seccion(q, q['Em_MPa'])
    assert ybar == pytest.approx(h / 2)
    assert D == pytest.approx(q['Em_MPa'] * q['b_mm'] * h ** 3 / 12)


@pytest.mark.parametrize('Ec', [24000.0, 30000.0, 36000.0])
def test_la_integral_de_tensiones_reproduce_N_cero_y_M(Ec):
    # Integracion numerica independiente de sx(y) sobre el canto: N=0 y M=qL^2/8
    q, b = 8.0, P['b_mm']
    ybar, D = seccion(P, Ec)
    M = q * P['L_mm'] ** 2 / 8
    n = 40000
    h = P['hm_mm'] + P['hc_mm']
    y = (np.arange(n) + 0.5) * h / n                      # puntos medios
    E = np.where(y < P['hm_mm'], P['Em_MPa'], Ec)
    sx = -E * M * (y - ybar) / D
    dA = b * h / n
    N = np.sum(sx * dA)
    Mint = -np.sum(sx * (y - ybar) * dA)
    assert abs(N) < 1e-6 * np.sum(np.abs(sx) * dA)
    assert Mint == pytest.approx(M, rel=1e-6)


def test_escalamiento_lineal_con_q():
    r1 = referencia(P, 8.0, 30000.0)
    r2 = referencia(P, 16.0, 30000.0)
    for k in r1:
        assert r2[k] == pytest.approx(2 * r1[k], rel=1e-12)


def test_equilibrio_de_reacciones():
    for q in (6.4, 8.0, 9.6):
        r = referencia(P, q, 30000.0)
        assert r['RAy_N'] + r['RBy_N'] == pytest.approx(q * P['L_mm'])


def test_mas_rigidez_en_hormigon_reduce_flecha_y_sube_eje_neutro():
    r24, r36 = referencia(P, 8.0, 24000.0), referencia(P, 8.0, 36000.0)
    assert r36['flecha_mm'] < r24['flecha_mm']
    assert seccion(P, 36000.0)[0] > seccion(P, 24000.0)[0]


@pytest.mark.parametrize('campo', ['b_mm', 'hm_mm', 'hc_mm', 'Em_MPa'])
def test_rechaza_datos_no_positivos(campo):
    malo = dict(P, **{campo: 0.0})
    with pytest.raises(ValueError):
        seccion(malo, 30000.0)
    with pytest.raises(ValueError):
        seccion(P, -1.0)
