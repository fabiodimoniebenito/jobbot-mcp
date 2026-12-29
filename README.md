# jobbot-mcp

Servidor MCP de [jobbot](https://github.com/fabiodimoniebenito/jobbot-AI): deja que tu agente (Claude Desktop, Claude
Code o cualquier cliente MCP) busque ofertas, vigile empresas recién financiadas y prepare CV y carta para que los
revises y envíes tú. **Nunca envía, borra ni toca tu correo, tus ajustes o el contenido de tus CVs.**

**Estado:** en desarrollo, fases M1 (lectura y tareas) y M2 (puntúa y redacta tu agente, y gestiona
búsquedas, empresas, rondas y CVs). Aún no está en PyPI:
se instala desde el código. El rumbo y las
decisiones están en jobbot-AI: [D90 a D95](https://github.com/fabiodimoniebenito/jobbot-AI/blob/main/docs/DECISIONES.md)
y [el plan de M2](https://github.com/fabiodimoniebenito/jobbot-AI/blob/main/docs/planes/PLAN-M2.md).

## Herramientas

| Herramienta | Qué hace | |
|---|---|---|
| `estado` | Qué falta por configurar en jobbot (modelo, CV, navegador del PDF, fuentes) | lectura |
| `listar_ofertas`, `ver_oferta` | Ofertas guardadas, por páginas, y una entera | lectura |
| `para_enviar` | Lo que tienes listo para revisar y enviar (lo envías tú) | lectura |
| `listar_busquedas`, `listar_empresas`, `listar_rondas` | Búsquedas del radar, empresas vigiladas y rondas Pre-Seed/Seed | lectura |
| `ver_tarea` | Cómo va una tarea lanzada | lectura |
| `ejecutar_busqueda`, `ejecutar_radar`, `ejecutar_empresa` | Traer ofertas nuevas (con tus claves de Adzuna/Jooble) | tarea |
| `sincronizar_semilla`, `buscar_empleo_ronda` | Rondas nuevas de Tech.eu y la página de empleo de una empresa | tarea |
| `crear_busqueda`, `editar_busqueda`, `pausar_busqueda` | Las búsquedas del radar | guarda |
| `vigilar_empresa`, `pausar_empresa`, `filtrar_empresa`, `quitar_filtro_empresa` | Las empresas vigiladas y su filtro | guarda |
| `vigilar_ronda`, `descartar_ronda`, `recuperar_ronda` | Vigilar la empresa de una ronda o quitarla de la lista | guarda |
| `descartar_oferta`, `recuperar_oferta` | Quitar una oferta de la lista o devolverla (una ya preparada sale de «Para enviar» y hay que prepararla otra vez para enviarla por correo) | guarda |
| `listar_cvs`, `revisar_cv` | Tus CVs, y uno entero (con tu contacto) para revisarlo | lectura |
| `texto_de_archivo` | Leer un CV de tu equipo (PDF, DOCX, TXT o MD) para darlo de alta | guarda |
| `importar_cv`, `confirmar_cv` | Guardar un CV nuevo sin confirmar y, cuando lo has revisado, confirmarlo | guarda |
| `contexto_puntuacion` | Las reglas, tu perfil y la oferta, para que la puntúe tu agente | lectura |
| `guardar_puntuacion` | Guardar esa nota; jobbot aplica su filtro y tu umbral | guarda |
| `contexto_adaptacion` | Tu CV, las reglas y la oferta, para que tu agente redacte (mira si sigue publicada) | lectura |
| `guardar_adaptacion` | Validar lo redactado contra tu CV y hacer el PDF (rehace el borrador si ya había) | guarda |
| `analizar_oferta` | Puntuar una oferta con el modelo de jobbot (gasta) | tarea |
| `preparar_oferta` | CV en PDF y carta con el modelo de jobbot (gasta; rehace el borrador si ya había) | tarea |

Las tareas vuelven al momento con un `tarea_id` y el agente las sigue con `ver_tarea`. El texto de las ofertas, webs y
rondas es dato no confiable: el servidor se lo dice al agente.

## Puntuar y preparar con tu suscripción

Por defecto puntúa y redacta tu agente, con la suscripción que ya pagas: no hace falta clave de API ni Ollama. jobbot
pone las reglas, quita del CV las competencias que no tienes y aplica tu filtro. La carta no se comprueba dato a dato:
revísala antes de enviarla.

Se usa tu CV predeterminado, salvo que pidas otro. Para dar de alta uno, dale al agente la ruta del archivo: jobbot quita
las competencias que no estén en él, el agente te enseña el resultado y no se usa hasta que lo confirmas. El texto del CV,
con tus datos de contacto, pasa a la conversación con tu agente.

En Claude Code hay dos atajos: `/mcp__jobbot__analizar <id>` y `/mcp__jobbot__preparar <id>`. `analizar_oferta` y
`preparar_oferta` usan el modelo configurado en jobbot y lo gastan: solo si se lo pides.

## Instalar desde el código

Necesitas Python 3.13 y jobbot (con Chromium para el PDF: `jobbot instalar`).

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install --require-hashes -r requirements.txt
.venv\Scripts\python -m pip install --no-deps -e <ruta a jobbot-AI>
.venv\Scripts\python -m pip install --no-deps -e .
```

Por defecto jobbot guarda sus datos en `%LOCALAPPDATA%\jobbot` (Windows) o `~/.local/share/jobbot`; `JOBBOT_DATA`
elige otra carpeta (por ejemplo la `data` de tu jobbot para compartir la base con la web).

## Configurar el cliente

**Claude Code:**

```powershell
claude mcp add jobbot --env JOBBOT_DATA=C:\ruta\a\tus\datos -- C:\ruta\a\jobbot-mcp\.venv\Scripts\jobbot-mcp.exe
```

**Claude Desktop** (`claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "jobbot": {
      "command": "C:\\ruta\\a\\jobbot-mcp\\.venv\\Scripts\\jobbot-mcp.exe",
      "env": { "JOBBOT_DATA": "C:\\ruta\\a\\tus\\datos" }
    }
  }
}
```

**MCP Inspector** (para ver las herramientas sin agente):

```powershell
npx @modelcontextprotocol/inspector C:\ruta\a\jobbot-mcp\.venv\Scripts\jobbot-mcp.exe
```

## Desarrollo

```powershell
.venv\Scripts\python -m pip install --require-hashes -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

Los tests no usan red ni modelo: los datos van a una carpeta temporal y el modelo es el de la demo de jobbot. Reglas
del proyecto en `CLAUDE.md`.

Licencia MIT.
