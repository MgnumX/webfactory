# WebFactory v1.0

Sistema privado y reutilizable de producción web asistida por IA. Una sola skill coordina brief, investigación verificable, tres referencias complementarias, REA selectivo, UI/UX Pro Max, Taste, Impeccable, QA independiente y entrega. El objetivo es conseguir resultados comerciales sin sacrificar calidad técnica.

## Uso rápido

En OpenCode, con la skill instalada:

```text
@webfactory
Cliente: [nombre y ciudad]
Sector: [rubro]
Objetivo: [reservas/contactos/ventas]
Fuentes: [URLs, si existen]
Modo: pro
Acción: full
```

No necesitas rellenar todos los campos: el agente documentará supuestos y preguntas que realmente bloquean el trabajo. `full` termina en staging o informe; publicar requiere aprobación expresa. Para retomar: `@webfactory resume`. Para una auditoría sin rediseñar: `@webfactory audit`.

| Modo | Uso |
|---|---|
| lite | Landing sencilla, rápido y acotado |
| pro | Personalizado, modo predeterminado |
| elite | Integraciones y análisis más profundos |

## Instalar desde el repositorio (una vez publicado)

OpenCode admite `~/.agents/skills` y `~/.config/opencode/skills`. Con acceso SSH a GitHub:

```bash
mkdir -p ~/.agents/skills
git clone git@github.com:MgnumX/webfactory.git ~/.agents/skills/webfactory
```

Actualizar: `git -C ~/.agents/skills/webfactory pull --ff-only`. No sobrescribas cambios locales. Otros agentes compatibles con Agent Skills pueden usar el directorio completo en su ruta de skills configurada; comprueba su documentación. Para Claude Code, por ejemplo, se puede copiar a `~/.claude/skills/webfactory` si esa es la ubicación configurada. Evita duplicar el ID en varias rutas. Reinicia la sesión si tu agente no descubre la skill.

Sin GitHub: extrae `skill.zip`, que contiene `webfactory/`, a la ruta de skills de tu agente. En ChatGPT, si tu cuenta admite importar skills, usa `/skills` y sube el ZIP. Los agentes sin shell pueden leer SKILL.md y sus referencias directamente; no podrán afirmar ejecución de tareas que requieran herramientas ausentes.

## Dependencias externas (opcionales)

No se instalan al cargar WebFactory. Consulta los repos oficiales y revisa comandos/permisos antes de instalar. La skill registra fallbacks cuando faltan herramientas.

- REA: https://github.com/morluto/rea (análisis selectivo; MCP separado)
- UI/UX Pro Max: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
- Taste: https://github.com/Leonxlnx/taste-skill (design-taste-frontend)
- Impeccable: https://github.com/pbakaus/impeccable
- QA: navegador, Playwright o equivalente, Lighthouse, axe-core, herramientas del proyecto.

No ejecuta por sí sola una automatización autónoma: el agente coordina las etapas y usa las herramientas de las que dispone. No incluye un starter de Astro ni las skills de terceros; la elección de framework se adapta al proyecto. El inicializador requiere Python 3.9+ y solo usa la biblioteca estándar.

## Archivos y pruebas

`SKILL.md` es el controlador. `references/` guarda los procedimientos especializados. `assets/project/` contiene plantillas. `scripts/init_project.py` crea los documentos de trabajo sin sobreescribir archivos existentes.

```bash
python3 scripts/init_project.py /ruta/al/proyecto
python3 -m unittest discover -s scripts -p 'test_*.py'
```

Mantén cada cliente en un repositorio distinto. No subas notas, datos o secretos de clientes al repositorio maestro. Para nuevas versiones, modifica instrucciones, valida y prueba en proyectos reales; conserva un historial en Git.
