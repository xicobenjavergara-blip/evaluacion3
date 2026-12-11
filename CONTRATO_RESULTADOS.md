# Contrato de resultados y verificación
El archivo CSV debe conservar: identificador, malla, nx, nym, nyc, q [N/mm], Ec [MPa], estado, mensaje de error, números de elementos y nodos, u_c [mm], RAy/RBy [N], sx_m/sx_c [MPa], ruta del log.
Cantidades: u_c=UY en (2500,0) mm; sx_m=SX en (2500,150) mm y sx_c=SX en (2500,350) mm. Use el mismo procedimiento de recuperación para todas las mallas. Guarde signo y coordenadas; no promedie materiales.

Genere `salidas/verificacion.csv` con columnas: caso,prueba,valor,referencia,tolerancia,unidad,cumple,observacion.
Las filas de referencia deben identificarse como analíticas, nunca como resultados del motor.
Los casos con estado fallo se mantienen en el registro, pero se excluyen de gráficos y conclusiones hasta corregirlos.

Verificaciones mínimas:
- resultante nodal = -q*L y equilibrio de reacciones;
- APDL vs PyMAPDL en M1 con las mismas entradas;
- cambios entre M2 y M3 para UY y SX en los puntos indicados;
- escalamiento lineal con q a Ec fijo;
- diferencia con Euler-Bernoulli, sin imponer identidad entre idealizaciones.

Proponga y documente pruebas adicionales cuando se necesiten. `tests/test_malla.py` comprueba solo el soporte geométrico suministrado; no verifica el modelo que usted complete.
