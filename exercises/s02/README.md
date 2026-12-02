# Ejercicio de la sección 2

Repara una fila de tabla que perdió contexto. Completa `starter.py` para que el
chunk resultante conserve:

1. la celda solicitada y todos los encabezados;
2. el HTML fuente;
3. la página de origen;
4. el mismo `chunk_id` al ejecutar dos veces con la misma entrada.

La solución de referencia está en `solution.py`. El check es offline:

```powershell
uv run --frozen pytest exercises/s02
```
