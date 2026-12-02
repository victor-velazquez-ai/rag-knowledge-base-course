# Arquitectura

El flujo del curso conserva artefactos entre etapas para que una captura no
dependa de volver a pagar o descargar modelos:

1. Las fuentes ficticias generan PDFs y `data/corpus-manifest.json`.
2. Docling produce JSON canónico, Markdown y HTML de tablas.
3. `HybridChunker` separa `embed_text` de `page_content` citable.
4. OpenAI crea una sola caché de embeddings, validada por hash y dimensión.
5. PostgreSQL guarda una tabla física por schema allowlisted de tenant; ACL y
   tenant se filtran antes de `LIMIT`.
6. Retrieval, RAPTOR, grounding y CRAG consumen los mismos hashes congelados.
7. Cada demo escribe salida sin editar, `run.json` y un manifest SHA-256.

`rag_course.db` serializa el lifecycle del Postgres de grabación. El alumno usa
el mismo contrato de conexión con `compose.yaml`. El baseline exacto no crea un
índice aproximado: pgvector calcula distancia coseno sobre las 87 filas.

La seguridad no es una etapa posterior. La identidad confiable resuelve tenant
y roles; esos valores seleccionan schema y predicados SQL antes del shortlist.
Las citas solo pueden apuntar a spans que entraron en el contexto final.
