"""Arranque por stdio: `jobbot-mcp` o `py -m jobbot_mcp`. `jobbot-mcp instalar` descarga el Chromium del PDF y
`jobbot-mcp cvs` lista o borra CVs: son para la persona, en su terminal.

En stdio, stdout es del protocolo y jobbot hace `print`. Mientras sirve, el SDK (mcp 2.x) aparta el descriptor 1 a
stderr y escribe el protocolo por una copia privada; aquí solo hay que cubrir lo de antes de servir (importar jobbot y
arrancar), sin tocar `sys.stdout` después: si apuntara a stderr, el SDK sacaría el protocolo por ahí (D92)."""
import logging
import subprocess
import sys
from contextlib import redirect_stdout

from jobbot_mcp import CONTRATO


def preparar() -> None:
    """Importa jobbot, comprueba el contrato y registra el proceso. Sale con código 1 si el contrato no encaja."""
    with redirect_stdout(sys.stderr):
        from jobbot.services import agente

        if agente.VERSION_CONTRATO != CONTRATO:
            print(f"jobbot-mcp necesita la versión {CONTRATO} del contrato de jobbot y la instalada trae la "
                  f"{agente.VERSION_CONTRATO}: instala la versión de jobbot que pide jobbot-mcp (pyproject.toml).",
                  file=sys.stderr)
            sys.exit(1)
        agente.arrancar()  # cierra las tareas de procesos que ya no existen (D91)


def _orden_de_jobbot(args: list[str]) -> list[str] | None:
    """Lo único de la terminal de jobbot que se ofrece aquí (D96), o None. Lo usa la persona, no el agente: con uvx el
    comando `jobbot` no existe, y hace falta para el Chromium del PDF y para borrar un CV sin la web."""
    if args in (["instalar"], ["instalar", "--si"], ["cvs"]):
        return args
    if len(args) == 3 and args[:2] == ["cvs", "borrar"] and args[2].isdecimal():
        return args
    return None


def main() -> None:
    if args := sys.argv[1:]:
        if (orden := _orden_de_jobbot(args)) is None:
            sys.exit("Uso: jobbot-mcp (servidor MCP por stdio), jobbot-mcp instalar [--si], jobbot-mcp cvs o "
                     "jobbot-mcp cvs borrar <id>")
        # con este mismo Python: cada versión de Playwright pide su propio Chromium. -P: sin la carpeta actual en la
        # ruta de importación, para que no se cuele otro `jobbot`
        sys.exit(subprocess.run([sys.executable, "-P", "-m", "jobbot", *orden], check=False).returncode)
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    preparar()
    from jobbot_mcp.servidor import crear_servidor

    crear_servidor().run("stdio")


if __name__ == "__main__":
    main()
