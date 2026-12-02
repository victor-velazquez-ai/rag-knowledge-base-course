# RAG avanzado: knowledge base empresarial y RAPTOR

Repositorio reproducible del curso 03 en español. Construye y mide una base de
conocimiento empresarial con Docling, PostgreSQL/pgvector, búsqueda híbrida,
reranking, RAPTOR, ACL, aislamiento de tenants, citas y CRAG.

Northstar Health y Pinebridge Care son organizaciones ficticias. El corpus
describe operaciones internas, no contiene datos de pacientes y no ofrece
consejo médico.

## Preparación en tres comandos

```powershell
git clone https://github.com/victor-velazquez-ai/rag-knowledge-base-course.git
cd rag-knowledge-base-course
uv sync --frozen --python 3.12 --extra recording-postgres
```

Comprueba Python, paquetes, RAM, cachés y proveedores sin mostrar secretos:

```powershell
uv run --frozen python -m rag_course.config doctor
```

PyTorch se resuelve desde el índice CPU fijado en `uv.lock`. Hugging Face,
Docling, FastEmbed, uv y pip guardan sus cachés bajo `.cache/` dentro del repo.

## Proveedores

En pantalla y en las capturas solo se usan Claude y OpenAI.

- OpenAI: `gpt-6-luna` para chat y `text-embedding-3-small` con 1,536
  dimensiones para embeddings. Define `OPENAI_API_KEY` solo en el entorno del
  proceso. Toda llamada pasa por `rag_course.budget`: reserva el peor caso,
  respeta el límite agregado de US$1.50 y reutiliza la caché por hash.
- Claude Code: `--provider claude-sub` usa
  `langchain-claude-agent-sdk==0.2.0`, la sesión ya autenticada del CLI y
  Claude Haiku 5.5. La fábrica desactiva tools/MCP y aísla settings. Sus
  tokens, caché, costo y latencia no son métricas de la API y no se narran.
- Anthropic oficial: define `ANTHROPIC_API_KEY` y usa
  `--provider anthropic`; el modelo fijado es `claude-haiku-5-5`.

El repo no carga `.env` automáticamente. Nunca copies una clave a una captura,
un comando, un log o un commit.

## PostgreSQL

El camino del alumno usa la imagen con pgvector y digest fijados:

```powershell
docker compose up -d --wait
$env:RAG_DATABASE_URL = "postgresql+psycopg://rag:rag@127.0.0.1:55432/rag_course"
uv run --frozen python -m rag_course.demos.rag_2_4
docker compose down
```

La grabación usa un único servidor `embedded-postgres` reutilizable, ligado a
localhost y con datos en `.cache/pgdata`:

```powershell
uv run --frozen python -m rag_course.db up
uv run --frozen python -m rag_course.db status
uv run --frozen python -m rag_course.db down
```

No inicies dos servidores: todas las demos pasan por `rag_course.db`, que usa
un lock entre procesos. El primer arranque dentro del sandbox de grabación fue
rechazado por Windows con el error 87; el servidor se inició fuera del sandbox
y el helper reutilizó ese mismo PID, sin abrir Docker ni un segundo Postgres.
Las capturas finales miden PostgreSQL 18.6, pgvector 0.8.6 y un pico agregado de
155.086 MiB durante la reconciliación de 785 filas.

## Ejecutar los demos

Todos los módulos escriben su paquete en `artifacts/captures/rag-X-Y/` y lo
reflejan en `video-studio/assets/rag-es/rag-X-Y/` cuando ese workspace existe.

```powershell
# 1 · Medir
uv run --frozen python -m rag_course.demos.rag_1_1 --capture-dir artifacts/captures/rag-1-1
uv run --frozen python -m rag_course.demos.rag_1_2 --capture-dir artifacts/captures/rag-1-2

# 2 · Ingerir
uv run --frozen python -m rag_course.demos.rag_2_1 --capture-dir artifacts/captures/rag-2-1
uv run --frozen python -m rag_course.demos.rag_2_2 --capture-dir artifacts/captures/rag-2-2
uv run --frozen python -m rag_course.demos.rag_2_3 --capture-dir artifacts/captures/rag-2-3
uv run --frozen python -m rag_course.demos.rag_2_4 --capture-dir artifacts/captures/rag-2-4

# 3 · Recuperar
uv run --frozen python -m rag_course.demos.rag_3_1 --capture-dir artifacts/captures/rag-3-1
uv run --frozen python -m rag_course.demos.rag_3_2 --capture-dir artifacts/captures/rag-3-2
uv run --frozen python -m rag_course.demos.rag_3_3 --provider openai --capture-dir artifacts/captures/rag-3-3
uv run --frozen python -m rag_course.demos.rag_3_4 --provider openai --capture-dir artifacts/captures/rag-3-4
uv run --frozen python -m rag_course.demos.rag_3_5 --capture-dir artifacts/captures/rag-3-5

# 4 · RAPTOR
uv run --frozen python -m rag_course.demos.rag_4_1 --capture-dir artifacts/captures/rag-4-1
uv run --frozen python -m rag_course.demos.rag_4_2 --provider openai --capture-dir artifacts/captures/rag-4-2
uv run --frozen python -m rag_course.demos.rag_4_3 --capture-dir artifacts/captures/rag-4-3

# 5 · Empresa
uv run --frozen python -m rag_course.demos.rag_5_1 --capture-dir artifacts/captures/rag-5-1
uv run --frozen python -m rag_course.demos.rag_5_2 --capture-dir artifacts/captures/rag-5-2
uv run --frozen python -m rag_course.demos.rag_5_3 --capture-dir artifacts/captures/rag-5-3

# 6 · Grounding
uv run --frozen python -m rag_course.demos.rag_6_1 --provider claude-sub --capture-dir artifacts/captures/rag-6-1
uv run --frozen python -m rag_course.demos.rag_6_2 --provider claude-sub --capture-dir artifacts/captures/rag-6-2

# 7 · CRAG y entrega
uv run --frozen python -m rag_course.demos.rag_7_1 --provider openai --capture-dir artifacts/captures/rag-7-1
uv run --frozen python -m rag_course.demos.rag_7_2 --provider claude-sub --capture-dir artifacts/captures/rag-7-2
```

Recaptura secuencialmente, con control de RAM y sin repetir el parse frío:

```powershell
uv run --frozen python scripts/capture_all.py --provider claude-sub --dry-run
uv run --frozen python scripts/capture_all.py --provider claude-sub
uv run --frozen python scripts/capture_all.py --only rag-3-3 rag-3-4
```

`rag-2-1` recarga el JSON y el benchmark frío ya sellados; no vuelve a parsear.
El runner continúa después de un fallo para dejar una lista completa y sale con
código distinto de cero si alguna lección no terminó.

## Datos y artefactos

Los 44 documentos editables (34 Northstar y 10 Pinebridge) están en
`data/sources/`; sus PDFs incluyen el banner de ficción en cada página y en los
metadatos. El backbone congelado contiene 260 páginas, 785 chunks y 50 preguntas
gold. Una sola solicitud OpenAI produjo los embeddings del corpus, las preguntas
y los dos chunks de la revisión staged `2026.3`.

```powershell
uv run --frozen python scripts/generate_corpus.py
uv run --frozen python scripts/build_chunks.py
uv run --frozen python scripts/build_eval_v2.py
uv run --frozen python scripts/validate_data.py
uv run --frozen python scripts/build_embeddings.py
```

El parse frío de Docling se ejecuta aparte y uno por uno; no lo lances mientras
corre otro benchmark:

```powershell
uv run --frozen python scripts/parse_corpus.py
```

## Ejercicios y verificación

Cada sección es offline, determinista y no necesita claves:

```powershell
uv run --frozen pytest -q exercises/s01
uv run --frozen pytest -q exercises/s02
uv run --frozen pytest -q exercises/s03
uv run --frozen pytest -q exercises/s04
uv run --frozen pytest -q exercises/s05
uv run --frozen pytest -q exercises/s06
uv run --frozen pytest -q exercises/s07
```

Ejecuta todo con `make check` y califica los siete ejercicios con `make grade`.
En Windows sin GNU Make, el equivalente de `make check` es:

```powershell
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen pytest -q -m "not integration and not live" tests exercises
uv run --frozen python scripts/validate_data.py
uv run --frozen python scripts/validate_artifacts.py --offline
```

## Límites deliberados

El baseline exacto NumPy solo demuestra el mismo caché de embeddings; no se
presenta como pgvector. El RAPTOR del curso es determinista, no una reproducción
exacta de UMAP+GMM. El cross-encoder siempre se identifica como
`Xenova/ms-marco-MiniLM-L-6-v2`, cross-encoder reranker en CPU. Los fallos y
respuestas débiles permanecen sin editar en sus capturas.

## Licencia

MIT © 2026 Victor Miguel Velazquez Espitia.
