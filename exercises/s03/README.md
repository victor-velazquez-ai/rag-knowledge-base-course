# Ejercicio 3 · RRF reproducible

Combina dos rankings fijos con Reciprocal Rank Fusion (`k=60`). La solución
debe deduplicar cada canal, conservar los scores originales como evidencia y
recortar el shortlist sin hacer ninguna llamada de red.

```powershell
uv run --frozen pytest -q exercises/s03
```

