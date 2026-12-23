"""Servidor MCP de jobbot (D90, D92): cada herramienta es una llamada a `jobbot.services.agente`."""
from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("jobbot-mcp")
except PackageNotFoundError:  # sin instalar (p. ej. desde el código sin `pip install -e`)
    __version__ = "0.0.0"

# El contrato de la fachada que conoce este servidor (`agente.VERSION_CONTRATO`): si jobbot trae otro, no arranca
CONTRATO = 2
