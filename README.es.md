# WebFactory

[English](README.md) | Español

Una Agent Skill reutilizable para crear sitios web de negocios mediante un flujo documentado: brief, investigación basada en evidencia, diseño e implementación originales, QA independiente y entrega.

## Estado del proyecto

v1.0.0 es la primera versión pública.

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

Ejecuta estos comandos desde una copia de WebFactory. El preflight solo consulta herramientas permitidas y lee manifiestos de skills; no instala herramientas ni realiza peticiones de red.

```bash
python3 scripts/preflight.py
python3 scripts/quality_gate.py /ruta/al/proyecto init
python3 scripts/quality_gate.py /ruta/al/proyecto status
python3 scripts/quality_gate.py /ruta/al/proyecto next
```

El inicializador crea `.webfactory/STATE.json`; usa `init` para añadir solo ese archivo a un proyecto existente, sin reemplazar otros. `quality_gate.py` registra los hashes de las evidencias requeridas, detecta cambios y retoma desde la primera fase incompleta/caducada. Completar con destino producción también exige que pasen los bloqueos de QA y una nota documental de aprobación; el script nunca despliega y una persona debe verificar quién aprobó.

`python3 scripts/evaluate.py validate` valida tres briefs ficticios y seis casos de robustez. No ejecuta un modelo ni puntúa sitios. Consulta [`references/evaluation.md`](references/evaluation.md) para el protocolo comparativo pareado; los resultados requieren registros reales de ejecución y revisión independiente.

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
