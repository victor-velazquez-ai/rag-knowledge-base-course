# Ejercicio de la sección 1

Agrega una pregunta contestable y su control negativo al gold set ficticio.
Completa `starter.py` para validar que:

1. ambos registros cumplen el esquema de `GoldenQuestion`;
2. los gold de chunk y documento existen en los artefactos v2;
3. el control negativo incluye al menos un ID en `must_not_retrieve`;
4. los dos `query_id` son diferentes.

La solución de referencia está en `solution.py`. El check es offline:

```powershell
uv run --frozen pytest exercises/s01
```
