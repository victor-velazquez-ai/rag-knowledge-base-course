# Política de proveedores

Las demos y capturas del curso muestran únicamente Claude y OpenAI.

- OpenAI chat: `gpt-6-luna`.
- OpenAI embeddings: `text-embedding-3-small`, 1,536 dimensiones.
- Claude por API: `claude-haiku-5-5` con `ChatAnthropic`.
- Claude por suscripción: perfil `claude-sub`, alias CLI `haiku`, mostrado como
  Claude Haiku 5.5.
- Reranking: `Xenova/ms-marco-MiniLM-L-6-v2`, descrito siempre como
  cross-encoder reranker en CPU, no como modelo generativo.

Toda llamada OpenAI pasa por el ledger con reserva previa, cap agregado de
US$1.50 y caché por hash. Las cifras de tokens, caché, costo y latencia del
transporte `claude-sub` no son cifras de la API Anthropic y no son narrables.

El adaptador `claude-sub` desactiva tools y MCP, y no hereda settings del
usuario. Las claves solo se leen del entorno del proceso; nunca se cargan desde
el repo ni se escriben en capturas.
