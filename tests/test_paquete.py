"""Lo que se publica en PyPI (D96): jobbot-mcp con el código de jobbot dentro, y nada que no esté previsto."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("setuptools", reason="construir el paquete necesita setuptools (requirements-dev.txt)")

RAIZ = Path(__file__).resolve().parent.parent
GUION = RAIZ / ".github" / "paquete.py"
_spec = importlib.util.spec_from_file_location("paquete", GUION)
paquete = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(paquete)


def _copia(destino: Path) -> Path:
    shutil.copytree(RAIZ / "jobbot_mcp", destino / "jobbot_mcp", ignore=shutil.ignore_patterns("__pycache__"))
    for nombre in ("pyproject.toml", "README.md", "LICENSE"):
        shutil.copy(RAIZ / nombre, destino)
    return destino


def _construir(proyecto: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GUION), "dist", *args], cwd=proyecto, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=120)


@pytest.fixture(scope="module")
def wheel(tmp_path_factory) -> zipfile.ZipFile:
    proyecto = _copia(tmp_path_factory.mktemp("proyecto"))
    for suelto in (".env", "PENDIENTE.md", "jobbot_mcp/.env", "jobbot_mcp/jobbot.db"):  # no deben entrar
        (proyecto / suelto).write_text("secreto", encoding="utf-8")
    r = _construir(proyecto)
    assert r.returncode == 0, r.stderr[-2000:]
    with zipfile.ZipFile(next((proyecto / "dist").glob("*.whl"))) as z:
        yield z


def test_lleva_jobbot_dentro_sin_la_web_ni_nada_suelto(wheel):
    nombres = wheel.namelist()
    assert paquete.OBLIGATORIOS <= set(nombres)
    assert not [n for n in nombres if n.startswith("jobbot/web/") or n.endswith((".env", ".db", ".md", ".pdf"))]


def test_no_depende_de_jobbot(wheel):
    """jobbot no está en PyPI: si se pidiera, no se instalaría, o se instalaría lo que alguien subiera con ese nombre."""
    meta = wheel.read(next(n for n in wheel.namelist() if n.endswith("METADATA"))).decode("utf-8")
    pide = [x.split(":", 1)[1].strip() for x in meta.splitlines() if x.startswith("Requires-Dist:")]
    assert pide and not [x for x in pide if x.startswith("jobbot")] and "git+" not in "".join(pide)


def test_un_archivo_no_previsto_impide_publicar(wheel, tmp_path):
    dist = Path(wheel.filename).parent
    shutil.copytree(dist, tmp_path / "dist")
    paquete.comprobar_contenido(tmp_path / "dist")
    with zipfile.ZipFile(next((tmp_path / "dist").glob("*.whl")), "a") as z:
        z.writestr("jobbot/plantilla/.env", "CLAVE=secreta")
    with pytest.raises(ValueError, match="no previstos"):
        paquete.comprobar_contenido(tmp_path / "dist")


def test_la_etiqueta_tiene_que_ser_la_de_la_version(tmp_path):
    r = _construir(_copia(tmp_path), "v9.9.9")
    assert r.returncode == 1 and "etiqueta" in r.stderr and not (tmp_path / "dist").exists()


def test_una_version_alfa_no_se_construye(tmp_path):
    """publicar.yml la mandaría a PyPI: solo manda a TestPyPI las rc."""
    proyecto = _copia(tmp_path)
    toml = (proyecto / "pyproject.toml").read_text(encoding="utf-8")
    alfa = re.sub(r'(?m)^version = "[^"]+"', 'version = "0.1.0a1"', toml, count=1)
    (proyecto / "pyproject.toml").write_text(alfa, encoding="utf-8")
    r = _construir(proyecto, "v0.1.0a1")
    assert r.returncode == 1 and "X.Y.ZrcN" in r.stderr


def test_solo_se_publica_el_commit_fijo_de_jobbot():
    fijo = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["jobbot-mcp"]["jobbot"]

    def origen(url, commit):
        return json.dumps({"url": url, "vcs_info": {"vcs": "git", "commit_id": commit}})

    paquete.comprobar_origen(origen(fijo["git"], fijo["commit"]), fijo)
    for malo in (None, json.dumps({"url": "file:///E:/jobbot", "dir_info": {"editable": True}}),
                 origen(fijo["git"], "0" * 40), origen("https://github.com/otro/jobbot-AI", fijo["commit"])):
        with pytest.raises(ValueError, match="commit fijo"):
            paquete.comprobar_origen(malo, fijo)


def test_las_dependencias_de_jobbot_tienen_que_estar_todas():
    paquete.comprobar_dependencias(["mcp>=2.4,<3", "a>=1,<2", "b==1.0"], ["a<2,>=1", "b==1.0", 'c>=1; extra == "web"'])
    for del_mcp in (["mcp>=2.4,<3", "a>=1,<2"], ["mcp>=2.4,<3", "a>=1,<3", "b==1.0"]):
        with pytest.raises(ValueError, match="dependencias de jobbot"):
            paquete.comprobar_dependencias(del_mcp, ["a<2,>=1", "b==1.0"])
