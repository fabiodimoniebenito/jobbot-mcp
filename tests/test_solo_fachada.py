"""El MCP solo usa la fachada de jobbot (D90, D92): cualquier otro módulo de jobbot podría saltarse lo que la fachada
valida o prohíbe (enviar, borrar, Gmail, Ajustes)."""
import ast
from pathlib import Path

PAQUETE = Path(__file__).resolve().parent.parent / "jobbot_mcp"
PERMITIDO = "jobbot.services.agente"


def _imports_de_jobbot(codigo: str) -> list[str]:
    usados = []
    for nodo in ast.walk(ast.parse(codigo)):
        if isinstance(nodo, ast.Import):
            usados += [a.name for a in nodo.names if a.name.split(".")[0] == "jobbot"]
        elif isinstance(nodo, ast.ImportFrom) and nodo.module and nodo.module.split(".")[0] == "jobbot":
            usados += [f"{nodo.module}.{a.name}" for a in nodo.names]
    return usados


def _permitido(nombre: str) -> bool:
    return nombre == PERMITIDO


def test_solo_importa_la_fachada():
    for archivo in PAQUETE.rglob("*.py"):
        usados = [n for n in _imports_de_jobbot(archivo.read_text(encoding="utf-8")) if not _permitido(n)]
        assert not usados, f"{archivo.name} importa {usados}: solo vale {PERMITIDO}"


def test_detecta_un_import_prohibido():
    """La comprobación misma: un import de otro módulo de jobbot no pasa."""
    for codigo in ("from jobbot.services import acciones", "import jobbot.infra.gmail",
                   "from jobbot.infra.gmail import send_mail", "from jobbot import config"):
        assert [n for n in _imports_de_jobbot(codigo) if not _permitido(n)], codigo
