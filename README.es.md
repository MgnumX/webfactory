# WebFactory

[English](README.md) | Español

Una Agent Skill reutilizable para crear sitios web de negocios mediante un flujo documentado: brief, investigación basada en evidencia, diseño e implementación originales, QA independiente y entrega.

## Estado del proyecto

v1.1.0 refuerza los gates de QA y evaluación basados en evidencias. El benchmark comparativo de sitios sigue pendiente (0/9 pares); no se afirma superioridad comparativa.

## Licencia

[MIT](LICENSE) cubre el contenido original de WebFactory; consulta la [auditoría de procedencia](PROVENANCE.md).

## Por qué WebFactory

Frente a prompts ad hoc, WebFactory registra fuentes y supuestos, separa diseño, implementación y revisión, y exige aprobación antes de publicar en producción. Úsala si necesitas un proceso repetible para distintos proyectos de clientes. Es una skill de orquestación, no un framework web, starter ni servicio de despliegue autónomo. Usa las herramientas disponibles en tu agente; las herramientas de terceros opcionales no están incluidas ni se instalan automáticamente.

## Instalación

La [Skills CLI](https://github.com/vercel-labs/skills) requiere Node.js 22.20 o posterior. Detecta agentes compatibles y permite elegir la skill y el alcance de instalación:

```bash
# Instalar en el proyecto actual
npx skills add MgnumX/webfactory --skill webfactory

# O instalar para tu usuario
npx skills add MgnumX/webfactory --skill webfactory --global
```

Sin la CLI, clona el repositorio en la carpeta de skills configurada para tu agente. Para agentes que leen `~/.agents/skills`:

```bash
git clone https://github.com/MgnumX/webfactory.git ~/.agents/skills/webfactory
```

## Uso

Activa WebFactory con la sintaxis de skills de tu agente y adapta uno de estos ejemplos:

**Crear una landing para un negocio**

```text
Cliente: Café de ejemplo
Ciudad: Madrid
Sector: cafetería
Objetivo: reservas de mesas
Modo: lite
Acción: full
```

**Auditar un sitio existente sin rediseñarlo**

```text
Cliente: Café de ejemplo
Sitio web: https://example.com
Modo: pro
Acción: audit
Conserva el diseño actual; entrega solo hallazgos y prioridades.
```

**Retomar un proyecto**

```text
Modo: pro
Acción: resume
Continúa desde la primera fase incompleta o caducada de .webfactory/STATE.json.
```

Los modos son `lite`, `pro` (predeterminado) y `elite`. Las acciones incluyen `plan`, `build`, `audit`, `resume` y `full`. `full` termina en staging o con un informe de entrega; publicar en producción siempre requiere aprobación expresa por separado.

## Preflight y gates de evidencia

Ejecuta estos comandos desde una copia de WebFactory. Preflight consulta herramientas permitidas y manifiestos de skills del usuario/proyecto, incluidos los IDs upstream `design-taste-frontend` y `reverse-engineer-anything` cuando existen. Encontrar un manifiesto no implica que MCP/runtime esté conectado; esa capacidad figura como no comprobada. No instala herramientas ni realiza peticiones de red.

```bash
python3 scripts/preflight.py
python3 scripts/quality_gate.py /ruta/al/proyecto init
python3 scripts/quality_gate.py /ruta/al/proyecto status
python3 scripts/quality_gate.py /ruta/al/proyecto next
```

El inicializador crea `.webfactory/STATE.json` schema v2; usa `init` para añadir solo ese archivo a un proyecto existente, sin reemplazar otros. Las evidencias de fase son JSON tipado con un ID estable (QA usa una tabla con IDs fijos). Build registra un manifiesto SHA-256 de los artefactos; build, QA y handoff quedan ligados a esa revisión. QA permanece como `RECORDED` hasta que todos los IDs obligatorios estén en `PASS`.

Producción exige una aprobación estructurada para la revisión actual. Una persona debe verificarla fuera del script antes de registrarla; el script no autentica la identidad del aprobador ni despliega. Los hashes y esquemas detectan cambios y registros mal formados, no afirmaciones falsas ni manifiestos incompletos.

Comprueba el texto generado de un plan antes de aceptarlo como entrega:

```bash
python3 scripts/evaluate.py contract /ruta/privada/plan.md
```

Las opciones `--schedule-requested`, `--inspected-asset ID` y `--approved-destination VALOR` son declaraciones del llamador, no hechos verificados. El verificador detecta patrones léxicos concretos; no sustituye una revisión semántica o factual.

`python3 scripts/evaluate.py validate` valida tres briefs ficticios y seis casos de robustez. No ejecuta un modelo ni puntúa sitios. El comparador exige logs reales con hash y evidencia de puntuación estructurada; solo calcula deltas al completar las 18 ejecuciones previstas sin intentos fallidos. Independencia y cegamiento del revisor son declaraciones, no autenticaciones. Consulta [`references/evaluation.md`](references/evaluation.md) para el protocolo y sus límites.

## Pruebas

El inicializador y las pruebas requieren Python 3.9+ y usan la biblioteca estándar:

```bash
python3 -m unittest discover -s scripts -p 'test_*.py'
python3 scripts/evaluate.py validate
```

GitHub Actions ejecuta ambas comprobaciones en cada push y pull request hacia `main`.

## Documentación y contribuciones

- [`SKILL.md`](SKILL.md): instrucciones del workflow
- [`references/`](references/): guías de investigación, diseño, QA y entrega
- [`references/playbooks/`](references/playbooks/): hospitalidad, fotografía y comercio local
- [`evals/`](evals/): fixtures ficticios de evaluación y robustez
- [`assets/project/`](assets/project/): plantillas no destructivas para proyectos
- [`CONTRIBUTING.md`](CONTRIBUTING.md): guía para contribuir
- [`PROVENANCE.md`](PROVENANCE.md): auditoría de contenido y referencias externas
