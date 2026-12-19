"""Los tests nunca tocan datos reales: antes de importar jobbot, su carpeta de datos pasa a una temporal y el CV es el
inventado de la demo. Sin red ni modelo real: el modelo es el de la demo de jobbot (reglas fijas)."""
import importlib.util
import os
import shutil
import tempfile
import threading
from pathlib import Path

import pytest

_DATOS = Path(tempfile.mkdtemp(prefix="jobbot-mcp-tests-"))
os.environ["JOBBOT_DATA"] = str(_DATOS)  # jobbot calcula sus rutas al importarse: tiene que ir antes
os.environ["CV_FILE"] = str(Path(importlib.util.find_spec("jobbot").origin).parent / "datos_demo" / "cv_demo.json")

from jobbot import config  # noqa: E402  (carga el .env de quien ejecuta: se quitan sus ajustes justo después)

for _clave in [*config.AJUSTES, "JOBBOT_SECRET"]:
    os.environ.pop(_clave, None)
os.environ["LLM_PROVIDER"] = "demo"
assert config.DATA_DIR == _DATOS, "jobbot no está usando la carpeta temporal de los tests"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def ofertas_demo():
    """Las ofertas y rondas inventadas de la demo de jobbot, cargadas una vez en la base temporal."""
    from jobbot.services import demo

    demo.cargar()
    yield
    for hilo in threading.enumerate():  # una tarea que siga escribiría con la carpeta ya borrada
        if hilo.name.startswith("tarea-"):
            hilo.join(timeout=10)
    shutil.rmtree(_DATOS, ignore_errors=True)


@pytest.fixture
async def cliente(ofertas_demo):
    from mcp import Client

    from jobbot_mcp.servidor import crear_servidor

    async with Client(crear_servidor(), raise_exceptions=True) as c:
        yield c
