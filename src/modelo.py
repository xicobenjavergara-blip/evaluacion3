"""Modelo a completar. Use metodos PyMAPDL en los bloques evaluados."""
import math
from malla_2d import crear_malla, fuerzas_superiores

def propiedades(mapdl,p,Ec):
    """PLANE182, KEYOPT(1)=2, KEYOPT(3)=3, R(1)=b.
    Material 1: Em,num. Material 2: Ec,nuc. Activar TYPE,REAL.

    Equivalente APDL (bloque 1 de apdl/modelo_base.mac):
      ET,1,PLANE182 / KEYOPT,1,1,2 / KEYOPT,1,3,3 / R,1,ANCHO
      MP,EX,1,EMAD / MP,PRXY,1,NUMAD / MP,EX,2,ECON / MP,PRXY,2,NUCON
      TYPE,1 / REAL,1
    """
    mapdl.et(1,p['tipo'])                  # ET,1,PLANE182
    mapdl.keyopt(1,1,p['keyopt_1'])        # KEYOPT(1)=2: deformaciones mejoradas
    mapdl.keyopt(1,3,p['keyopt_3'])        # KEYOPT(3)=3: tension plana con espesor
    mapdl.r(1,p['b_mm'])                   # R,1,b: espesor = ancho de la viga
    mapdl.mp('EX',1,p['Em_MPa'])           # material 1: madera (isotropa efectiva)
    mapdl.mp('PRXY',1,p['num'])
    mapdl.mp('EX',2,Ec)                    # material 2: hormigon
    mapdl.mp('PRXY',2,p['nuc'])
    mapdl.type(1)                          # atributos activos para los elementos
    mapdl.real(1)

def contorno_y_carga(mapdl,malla,q):
    """UX=UY=0 en A; UY=0 en B. Sin otras restricciones.
    Use fuerzas_superiores para una resultante -q*L. Restaure selecciones.

    Equivalente APDL (bloque 2 de apdl/modelo_base.mac):
      D,1,UX,0 / D,1,UY,0 / D,NROD,UY,0 / FCUM,REPL / *DO ... F,KK,FY,-FNOD ... *ENDDO
    """
    mapdl.d(int(malla.apoyo_a),'UX',0)     # apoyo A=(0,0): UX=UY=0
    mapdl.d(int(malla.apoyo_a),'UY',0)
    mapdl.d(int(malla.apoyo_b),'UY',0)     # apoyo B=(L,0): solo UY=0
    mapdl.fcum('REPL')                     # un F posterior reemplaza, no acumula
    with mapdl.non_interactive:            # el lazo se envia como un solo bloque
        for nodo,fy in fuerzas_superiores(malla,q):
            mapdl.f(int(nodo),'FY',float(fy))   # fy ya incluye signo (-) y la mitad en extremos
    mapdl.allsel('ALL')                    # restaura la seleccion completa

def _sx_por_material(mapdl,material,nodo):
    """SX nodal usando solo los elementos de un material (sin promediar la interfaz)."""
    mapdl.esel('S','MAT','',material)      # ESEL,S,MAT,,material
    mapdl.nsle('S')                        # NSLE,S: nodos de esos elementos
    try:
        return mapdl.get_value('NODE',int(nodo),'S','X')
    finally:
        mapdl.allsel('ALL')                # siempre se restaura la seleccion

def extraer(mapdl,malla):
    """POST1 y SET,LAST ya activos. Devuelva:
    u_c_mm, RAy_N, RBy_N, sx_m_MPa, sx_c_MPa.
    Consulte las tensiones S,X en (L/2,hm/2) y (L/2,hm+hc/2), por material.
    No use tensiones maximas en apoyos como cantidad de convergencia.
    Los IDs de consulta estan en malla.consulta_u, consulta_m y consulta_c.
    Ejemplo de consulta: mapdl.get_value('NODE',malla.consulta_u,'U','Y').

    Signos conservados (sin abs): u_c < 0 hacia abajo; reacciones > 0 hacia +Y;
    sx > 0 traccion. Equivalente APDL (bloque 4 de apdl/modelo_base.mac):
      *GET,UMID,NODE,NMID,U,Y / *GET,RAY,NODE,1,RF,FY / *GET,RBY,NODE,NROD,RF,FY
      ESEL,S,MAT,,1 / NSLE,S / *GET,SXM,NODE,NPMAD,S,X / ALLSEL,ALL  (idem material 2)
    """
    return dict(
        u_c_mm=mapdl.get_value('NODE',int(malla.consulta_u),'U','Y'),
        RAy_N=mapdl.get_value('NODE',int(malla.apoyo_a),'RF','FY'),
        RBy_N=mapdl.get_value('NODE',int(malla.apoyo_b),'RF','FY'),
        sx_m_MPa=_sx_por_material(mapdl,1,malla.consulta_m),
        sx_c_MPa=_sx_por_material(mapdl,2,malla.consulta_c),
    )

def ejecutar_caso(mapdl,p,malla_data,q,Ec,log_path):
    mapdl.finish(); mapdl.clear(); mapdl.prep7()
    propiedades(mapdl,p,Ec)
    m=crear_malla(malla_data['nx'],malla_data['nym'],malla_data['nyc'],p['L_mm'],p['hm_mm'],p['hc_mm'])
    # Geometria suministrada: no modifica la definicion mecanica.
    with mapdl.non_interactive:
        for nid,x,y in m.nodos:mapdl.n(int(nid),float(x),float(y),0.)
        for eid,mat,n1,n2,n3,n4 in m.elementos:
            mapdl.mat(int(mat)); mapdl.e(int(n1),int(n2),int(n3),int(n4))
    contorno_y_carga(mapdl,m,q)
    mapdl.allsel('ALL');mapdl.finish();mapdl.slashsolu()
    mapdl.antype('STATIC');mapdl.nlgeom('OFF');mapdl.outres('ALL','ALL')
    response=mapdl.solve()
    log_path.write_text(str(response),encoding='utf-8')
    mapdl.finish();mapdl.post1();mapdl.set('LAST');mapdl.rsys(0);mapdl.allsel('ALL')
    out=extraer(mapdl,m)
    for key in ['u_c_mm','RAy_N','RBy_N','sx_m_MPa','sx_c_MPa']:
        if key not in out or not math.isfinite(float(out[key])):
            raise ValueError('Salida ausente/no finita: '+key)
    mapdl.allsel('ALL');mapdl.finish()
    return dict(out,nelem=len(m.elementos),nnodos=len(m.nodos))
