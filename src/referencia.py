"""Referencia Euler-Bernoulli, independiente del solver; unidades N-mm-MPa.

Viga biapoyada de seccion bicapa (madera abajo, hormigon arriba) con ancho b
comun y carga lineal uniforme q [N/mm] hacia -Y sobre el borde superior.
Coordenada y medida desde la fibra inferior; interfaz en y = hm.

Hipotesis de viga: secciones planas, sin deformacion por cortante, union
perfecta y respuesta lineal. El modelo 2D del solver (PLANE182) no comparte
exactamente estas hipotesis, por lo que no se espera identidad entre ambos.
"""


def _capas(p, Ec):
    """Lista de capas (E [MPa], area [mm2], y_centroide [mm], inercia propia [mm4])."""
    b, hm, hc = p['b_mm'], p['hm_mm'], p['hc_mm']
    if min(b, hm, hc, p['Em_MPa'], Ec) <= 0:
        raise ValueError('Geometria y modulos deben ser positivos')
    return [
        (p['Em_MPa'], b * hm, hm / 2.0, b * hm ** 3 / 12.0),
        (Ec, b * hc, hm + hc / 2.0, b * hc ** 3 / 12.0),
    ]


def seccion(p, Ec):
    """Devuelva ybar_mm y D_N_mm2 usando ambas capas de ancho b.

    ybar = sum(E_i A_i y_i) / sum(E_i A_i)           (eje neutro ponderado por E)
    D    = sum E_i (I_i + A_i (y_i - ybar)^2)        (rigidez a flexion, N*mm2)
    """
    capas = _capas(p, Ec)
    ea = sum(E * A for E, A, _, _ in capas)
    ybar = sum(E * A * y for E, A, y, _ in capas) / ea
    D = sum(E * (I + A * (y - ybar) ** 2) for E, A, y, I in capas)
    return ybar, D


def referencia(p, q, Ec):
    """Devuelva flecha_mm (magnitud), RAy_N, RBy_N, sx_m_MPa y sx_c_MPa.

    Las tensiones corresponden a x=L/2; y=hm/2 y y=hm+hc/2.
    No use esta funcion para sustituir salidas del solver.

    Signos: reacciones positivas hacia +Y (la carga actua hacia -Y); flecha
    entregada como magnitud; sx > 0 es traccion. Con flexion positiva
    (compresion arriba del eje neutro): sx(y) = -E * M * (y - ybar) / D.
    """
    L = p['L_mm']
    if L <= 0:
        raise ValueError('Longitud no positiva')
    ybar, D = seccion(p, Ec)
    M = q * L ** 2 / 8.0                       # momento maximo en x = L/2 [N*mm]
    y_m = p['hm_mm'] / 2.0
    y_c = p['hm_mm'] + p['hc_mm'] / 2.0
    return dict(
        flecha_mm=5.0 * q * L ** 4 / (384.0 * D),
        RAy_N=q * L / 2.0,
        RBy_N=q * L / 2.0,
        sx_m_MPa=-p['Em_MPa'] * M * (y_m - ybar) / D,
        sx_c_MPa=-Ec * M * (y_c - ybar) / D,
    )
