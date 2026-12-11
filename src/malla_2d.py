"""Geometria suministrada: Q4 conformes, interfaz compartida, unidades mm."""
from dataclasses import dataclass
import numpy as np

@dataclass
class Malla:
    nodos: np.ndarray       # columnas [id,x,y]
    elementos: np.ndarray   # columnas [id,material,n1,n2,n3,n4]
    superiores: np.ndarray
    apoyo_a: int
    apoyo_b: int
    consulta_u: int
    consulta_m: int
    consulta_c: int
    dx: float

def crear_malla(nx,nym,nyc,L=5000.,hm=300.,hc=100.):
    if any(not isinstance(v,int) or v<2 or v%2 for v in [nx,nym,nyc]):
        raise ValueError('Divisiones pares y >=2 para conservar puntos de consulta')
    if min(L,hm,hc)<=0: raise ValueError('Geometria no positiva')
    ys=np.r_[np.linspace(0,hm,nym+1),hm+np.linspace(0,hc,nyc+1)[1:]]
    xs=np.linspace(0,L,nx+1)
    nodes=np.array([[j*(nx+1)+i+1,x,y] for j,y in enumerate(ys) for i,x in enumerate(xs)])
    elems=[]
    for j in range(nym+nyc):
        for i in range(nx):
            n1=j*(nx+1)+i+1;n2=n1+1;n4=n1+nx+1;n3=n4+1
            elems.append([len(elems)+1,1 if j<nym else 2,n1,n2,n3,n4])
    node=lambda i,j:j*(nx+1)+i+1
    return Malla(nodes,np.array(elems,dtype=int),
                 np.arange(node(0,nym+nyc),node(nx,nym+nyc)+1),
                 node(0,0),node(nx,0),node(nx//2,0),
                 node(nx//2,nym//2),node(nx//2,nym+nyc//2),L/nx)

def fuerzas_superiores(malla,q):
    """Carga lineal total q [N/mm]; no multiplicar otra vez por b."""
    forces=np.full(len(malla.superiores),-float(q)*malla.dx)
    forces[[0,-1]]*=0.5
    return list(zip(malla.superiores.astype(int),forces))
