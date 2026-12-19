"""Arranque por stdio: `jobbot-mcp` o `py -m jobbot_mcp`.

En stdio, stdout es del protocolo y jobbot hace `print`. Mientras sirve, el SDK (mcp 2.x) aparta el descriptor 1 a
stderr y escribe el protocolo por una copia privada; aquí solo hay que cubrir lo de antes de servir (importar jobbot y
arrancar), sin tocar `sys.stdout` después: si apuntara a stderr, el SDK sacaría el protocolo por ahí (D92)."""
import logging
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


def main() -> None:
    logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    preparar()
    from jobbot_mcp.servidor import crear_servidor

    crear_servidor().run("stdio")


if __name__ == "__main__":
    main()
