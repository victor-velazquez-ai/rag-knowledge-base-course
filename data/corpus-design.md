# Corpus v2: diseño y confusores

Este corpus es totalmente ficticio, está escrito en inglés y cubre solo operaciones internas. No contiene pacientes, datos clínicos ni consejo médico. Cada PDF muestra `FICTION — INTERNAL OPERATIONS ONLY — NO PATIENT DATA — NOT MEDICAL ADVICE` en la primera página, en el pie de todas las páginas y en sus metadatos.

## Objetivo de recuperación

La base imita una knowledge base empresarial pequeña pero desordenada: 34 documentos de Northstar Health y 10 de Pinebridge Care. Hay revisiones retiradas junto a revisiones activas, addenda regionales, títulos casi iguales entre tenants, solapamiento entre departamentos, FAQ imprecisas, códigos internos, acrónimos y respuestas alojadas en celdas. El manual `NSH-OPS-410` tiene 45 páginas; sus preguntas de síntesis requieren secciones distantes y no pueden resolverse con un único pasaje.

Las revisiones retiradas permanecen recuperables para que la evaluación pueda comprobar si el ranking prefiere por error una coincidencia literal antigua. `status`, `revision`, `effective_date`, `tenant_id` y `allowed_roles` son metadatos de cada chunk. Un sistema de producción debería aplicar además una política de vigencia; el baseline denso solo mide ranking y los demos posteriores muestran esa decisión explícitamente.

## Inventario Northstar Health

| Documento | Qué contiene | Confusor deliberado |
|---|---|---|
| `NSH-HR-101` | Handbook 2026: 18 días PTO, 5 de carryover, remoto hasta 3 días | `NSH-HR-101-2025`, FAQ y handbook Pinebridge contienen cifras distintas |
| `NSH-HR-101-2025` | Handbook retirado: 15 días PTO y 2 días remotos | Sus palabras coinciden literalmente con preguntas sobre la revisión anterior |
| `NSH-HR-101-SW` | Addendum Southwest: viernes presencial y formulario `NSH-FRM-118` | Anula solo una parte del handbook para una región |
| `NSH-HR-240` | Offboarding, entrevista y devolución de equipo | Solapa device return con dos documentos de IT |
| `NSH-HR-330` | Leave of absence, `LOA`, `PTO` y formulario `NSH-FRM-330` | Acrónimos y un ID exacto poco semántico |
| `NSH-HR-FAQ-01` | FAQ informal y aproximada de RR. HH. | Parafrasea reglas activas y conserva una cifra ya retirada |
| `NSH-IT-220` | Device and Access Policy 2026; retorno en 5 días laborables | Revisión 2025, offboarding HR y checklist IT |
| `NSH-IT-220-2025` | Revisión retirada; retorno en 10 días laborables | Coincidencia literal fuerte con la cifra antigua |
| `NSH-IT-520` | Recovery de service accounts; ticket `SEC-PRIV-7` | Restringido a `it_admin`; título casi igual en Pinebridge |
| `NSH-IT-230` | BYOD, cifrado y borrado remoto | Acrónimo BYOD y reglas cercanas a device policy |
| `NSH-IT-240` | MFA, reset y error `MFA-042` | Código exacto y lenguaje parecido a service-account recovery |
| `NSH-IT-310` | Incidentes de seguridad y categoría `SEC-P2` | Solapa incident reporting con compliance y operations |
| `NSH-IT-225` | Checklist técnico de offboarding `IT-OFF-5` | Devuelve el mismo equipo que HR, con plazo operacional distinto |
| `NSH-COMP-310` | Incident Reporting 2026; formulario `NSH-FRM-310` y plazo 24 h | Revisión 2025 y manual de operaciones repiten “incident” |
| `NSH-COMP-310-2025` | Revisión retirada; plazo 48 h | Confusor de revisión con mayor coincidencia literal |
| `NSH-COMP-320` | Tabla de retención por clase de registro | La respuesta vive en una sola celda |
| `NSH-COMP-900` | Audit Response Playbook | Documento ACL restringido a compliance |
| `NSH-COMP-450` | Due diligence de vendors y evidencia | Solapa onboarding con procurement |
| `NSH-FAC-120` | Emergency Procedure y código `FAC-RED` | Título casi igual en Pinebridge y solapa manual largo |
| `NSH-FAC-130` | Badge/access de edificios y `NSH-FRM-130` | “Access” compite con políticas IT |
| `NSH-FAC-210` | Maintenance SLA y error `BMS-E17` | SLA y código exacto; tabla de escalamiento relacionada |
| `NSH-OPS-410` | Manual de 45 páginas: apertura, downtime, facilities, escalamiento y training | Cinco preguntas requieren 3+ páginas distantes; muchos términos se repiten |
| `NSH-OPS-430` | Coordinación de incidentes operativos | Solapa con compliance e IT sin sustituir sus plazos |
| `NSH-OPS-440` | EHR downtime coordination, kit `DT-12` | Acrónimo y contenido relacionado disperso en el manual largo |
| `NSH-FIN-210` | Purchase approvals 2026 | Revisión retirada y tabla de procurement cambian umbrales |
| `NSH-FIN-210-2025` | Límites retirados de aprobación | Valores antiguos junto a la revisión activa |
| `NSH-PROC-110` | Vendor onboarding y ticket `VEN-NEW` | Solapa con due diligence de compliance |
| `NSH-PROC-220` | Tabla de límites de compra por importe | Respuesta de una celda y valores parecidos a finance |
| `NSH-TRN-110` | Security training y curso `TRN-SEC-4` | ID exacto y FAQ con nombre informal |
| `NSH-TRN-210` | Compliance training y ventana de 30 días | Sección distante del manual usa vocabulario diferente |
| `NSH-TRN-310` | New-hire onboarding y portal `LEARN-HUB` | Consulta ambigua “new person training” |
| `NSH-FAQ-001` | FAQ general con paráfrasis informales | Aproxima plazos y mezcla nombres de políticas |
| `NSH-OPS-460` | Tabla semanal de on-call por función | Respuesta en una celda; no contiene nombres de personas |
| `NSH-OPS-470` | Matriz de escalamiento por severidad | Códigos `OPS-S1…S4` compiten con `SEC-P1…P4` |

## Inventario Pinebridge Care

| Documento | Qué contiene | Confusor deliberado |
|---|---|---|
| `PBC-HR-101` | Handbook 2026: 12 días PTO y 1 día remoto | Mismo título/base ID que Northstar, valores diferentes |
| `PBC-HR-101-2025` | Handbook retirado: 10 días PTO | Dos revisiones del segundo tenant |
| `PBC-IT-220` | Device Policy: devolución en 7 días | Título casi idéntico a `NSH-IT-220` |
| `PBC-IT-520` | Recovery de cuentas privilegiadas | Restringido y muy similar al documento Northstar |
| `PBC-COMP-310` | Incident reporting: 36 h y formulario `PBC-FRM-310` | Misma intención con plazo y form ID distintos |
| `PBC-FIN-210` | Purchase approvals: manager hasta USD 2,500 | Título y estructura iguales, valor distinto |
| `PBC-FAC-120` | Emergency Procedure y código `PBC-FAC-AMBER` | Mismo título que Northstar |
| `PBC-OPS-410` | Operations manual breve | ID/título igual al manual largo, tenant diferente |
| `PBC-TRN-110` | Security training `PBC-TRN-A` | Curso exacto distinto |
| `PBC-FAQ-001` | FAQ general de Pinebridge | Parafrasea y redondea cifras del segundo tenant |

## Confusores por técnica

- Dense retrieval: preguntas usan sinónimos, abreviaturas, typos y vocabulario informal.
- FTS: form IDs, ticket categories, error codes y siglas exactas benefician coincidencia léxica.
- Rewriting: cinco consultas omiten tenant, departamento o tipo de formulario; una expansión acotada puede aclararlas o derivar.
- Revision awareness: seis preguntas tienen un pasaje retirado o FAQ con mayor coincidencia literal que el pasaje activo.
- Security: cuatro preguntas ACL y tres tenant negatives deben mostrar fugas en `demo-rag` y cero en el pipeline asegurado.
- RAPTOR-style: el manual largo separa apertura (p. 3), downtime (p. 22), facilities escalation (p. 34), training (p. 41) y closeout (p. 45).

## v3 lint

El lint v3 se ejecutó sobre los 44 Markdown y 44 archivos `facts.json` antes de
reemplazar el corpus v2. Revisó 223 hechos y 1,392 secciones fuente. Ninguna
frase de más de 40 caracteres apareció en más de dos secciones; dos frases se
repitieron y afectaron 4 secciones (0.287356 %, por debajo del objetivo de 5 %).
Todos los valores de hechos aparecieron literalmente en su sección, los 44
avisos estuvieron presentes una vez, y no hubo headings placeholder.

El primer run detectó diez usos ordinarios de palabras reservadas por la regla
v3 en siete documentos. Se hicieron solo estas sustituciones, sin cambiar un
hecho de diseño: `evaluation` → `assessment` en `NSH-COMP-450`; `prompt
dispatch` → `rapid dispatch` en `NSH-FAC-210`; tres usos de `prompt` →
`request`/`trigger` en `NSH-FAQ-001`; `authentication prompt` →
`authentication request` en `NSH-IT-220`; dos usos de `prompt` → `approval
request`/`mobile approval` en `NSH-IT-240`; `handoff prompt` → `handoff cue`
en `NSH-OPS-410`; y `this course` → `the awareness course` en `NSH-TRN-110`.
El segundo run pasó con cero palabras meta prohibidas, cero fallos de hechos y
cero headings genéricos. El reporte canónico es
`artifacts/benchmarks/corpus-lint-v3.json`; después del chunking se vuelve a
ejecutar para agregar la medición sobre los chunks HybridChunker reales.

La reconstrucción final partió de 1,354 secciones HybridChunker. Para respetar
la banda congelada de 700–1,200 sin borrar headings ni mezclar tablas, el
postproceso determinista une como máximo dos secciones de texto adyacentes de
la misma página cuando su texto contextualizado combinado no supera 250
tokens. Las tablas permanecen independientes y cada chunk conserva todas sus
referencias de origen. El resultado es 799 chunks, idénticos byte por byte en
dos runs. Sobre esos chunks, las mismas dos frases repetidas afectan 4 chunks
(0.500626 %), con máximo dos chunks por frase y cero violaciones.
