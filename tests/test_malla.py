import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
import pytest
from malla_2d import crear_malla, fuerzas_superiores

@pytest.mark.parametrize('nx,nym,nyc,ne',[(40,6,2,320),(80,12,4,1280),(160,24,8,5120)])
def test_conectividad(nx,nym,nyc,ne):
    m=crear_malla(nx,nym,nyc)
    assert len(m.elementos)==ne
    assert len(m.nodos)==(nx+1)*(nym+nyc+1)
    assert np.unique(m.nodos[:,1:],axis=0).shape[0]==len(m.nodos)
    assert np.allclose(m.nodos[m.consulta_m-1,1:],[2500.,150.])
    assert np.allclose(m.nodos[m.consulta_c-1,1:],[2500.,350.])
    xy=m.nodos[:,1:];conn=m.elementos[:,2:]-1
    vertices=xy[conn]
    area=(vertices[:,:,0]*np.roll(vertices[:,:,1],-1,axis=1)-vertices[:,:,1]*np.roll(vertices[:,:,0],-1,axis=1)).sum(axis=1)/2
    assert (area>0).all()
    assert np.isclose(area.sum(),5000.*400.)
    used1=set(m.elementos[m.elementos[:,1]==1,2:].ravel())
    used2=set(m.elementos[m.elementos[:,1]==2,2:].ravel())
    assert len(used1 & used2)==nx+1

def test_carga_consistente():
    m=crear_malla(40,6,2); f=fuerzas_superiores(m,8.)
    assert np.isclose(sum(v for _,v in f),-40000.)
    assert np.isclose(sum(m.nodos[n-1,1]*v for n,v in f),-100000000.)

def test_rechaza_divisiones_impares():
    with pytest.raises(ValueError):crear_malla(41,6,2)
