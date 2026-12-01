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
Continúa desde la próxima acción registrada en .webfactory/STATUS.md.
```

Los modos son `lite`, `pro` (predeterminado) y `elite`. Las acciones incluyen `plan`, `build`, `audit`, `resume` y `full`. `full` termina en staging o con un informe de entrega; publicar en producción siempre requiere aprobación expresa por separado.

## Pruebas

El inicializador y las pruebas requieren Python 3.9+ y usan la biblioteca estándar:

```bash
python3 -m unittest discover -s scripts -p 'test_*.py'
```

GitHub Actions ejecuta este comando en cada push y pull request hacia `main`.

## Documentación y contribuciones

- [`SKILL.md`](SKILL.md): instrucciones del workflow
- [`references/`](references/): guías de investigación, diseño, QA y entrega
- [`assets/project/`](assets/project/): plantillas no destructivas para proyectos
- [`CONTRIBUTING.md`](CONTRIBUTING.md): guía para contribuir
- [`PROVENANCE.md`](PROVENANCE.md): auditoría de contenido y referencias externas
