"""Construye el paquete de PyPI, con el código de jobbot dentro, y comprueba qué lleva (D96).

    python .github/paquete.py dist           # el jobbot instalado, para probar
    python .github/paquete.py dist v0.1.0    # para publicar: etiqueta y commit de jobbot comprobados
    python .github/paquete.py --jobbot       # qué jobbot instalar (el commit fijo de pyproject.toml)

jobbot no se publica aparte. Listas cerradas: lo que no esté previsto (un .env, un CV, una base) no se copia, y si aun
así apareciera, no se publica."""
import importlib.util
import json
import os
import re
import shutil
import sys
import tarfile
import tempfile
import tomllib
import zipfile
from importlib.metadata import distribution
from pathlib import Path

DATOS = {"jobbot/plantilla/cv.css", "jobbot/plantilla/cv.html.j2", "jobbot/datos_demo/cv_demo.json",
         "jobbot/datos_demo/ofertas.json", "jobbot/datos_demo/rondas.json"}
OBLIGATORIOS = DATOS | {"jobbot_mcp/__main__.py", "jobbot_mcp/servidor.py", "jobbot/__main__.py", "jobbot/cli.py",
                        "jobbot/services/agente.py"}
# sin jobbot/web/: la API de la interfaz, que el MCP no usa
CODIGO = re.compile(r"(jobbot_mcp|jobbot(?!/web/))/(\w+/)*\w+\.py")
METADATOS = re.compile(r"jobbot_mcp-[^/]+\.dist-info/(METADATA|WHEEL|RECORD|top_level\.txt|entry_points\.txt"
                       r"|licenses/LICENSE)")
SOLO_SDIST = re.compile(r"PKG-INFO|pyproject\.toml|setup\.cfg|README\.md|LICENSE"
                        r"|jobbot_mcp\.egg-info/([\w.-]+\.txt|PKG-INFO)")


def _previsto(nombre: str) -> bool:
    return nombre in DATOS or bool(CODIGO.fullmatch(nombre))


def _copiar(paquete: Path, destino: Path) -> None:
    for archivo in paquete.rglob("*"):
        nombre = archivo.relative_to(paquete.parent).as_posix()
        if archivo.is_file() and _previsto(nombre):
            (destino / nombre).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(archivo, destino / nombre)


def comprobar_origen(direct_url: str | None, fijo: dict) -> None:
    """Lo que se publica es el commit fijo, no el jobbot que haya en el equipo (pip anota de dónde lo instaló)."""
    origen = json.loads(direct_url or "{}")
    if (origen.get("url"), origen.get("vcs_info", {}).get("commit_id")) != (fijo["git"], fijo["commit"]):
        raise ValueError("El jobbot instalado no es el commit fijo de pyproject.toml: no se puede publicar.")


def _normal(requisitos: list[str]) -> set[str]:
    """Para comparar «a>=1,<2» con «a<2,>=1»."""
    return {",".join(sorted(re.sub(r"\s", "", r).replace("<", ",<").replace(">", ",>").replace("==", ",==").split(",")))
            .strip(",") for r in requisitos}


def comprobar_dependencias(del_mcp: list[str], de_jobbot: list[str]) -> None:
    """Las de jobbot se repiten en pyproject.toml, porque su código va dentro: tienen que ser las mismas."""
    suyas = _normal([r for r in de_jobbot if "extra ==" not in r])
    nuestras = _normal([r for r in del_mcp if not re.match(r"mcp\b", r)])
    if suyas != nuestras:
        raise ValueError(f"Las dependencias de jobbot no son las de pyproject.toml: {sorted(suyas ^ nuestras)}")


def comprobar_contenido(dist: Path) -> None:
    with zipfile.ZipFile(next(dist.glob("*.whl"))) as z:
        wheel = {n for n in z.namelist() if not n.endswith("/")}
    with tarfile.open(next(dist.glob("*.tar.gz"))) as t:
        sdist = {m.name.split("/", 1)[1] for m in t.getmembers() if not m.isdir()}
    sobran = {n for n in wheel if not _previsto(n) and not METADATOS.fullmatch(n)}
    sobran |= {n for n in sdist if not _previsto(n) and not SOLO_SDIST.fullmatch(n)}
    if sobran:
        raise ValueError(f"El paquete lleva archivos no previstos: {sorted(sobran)}")
    if faltan := (OBLIGATORIOS - wheel) | (OBLIGATORIOS - sdist):
        raise ValueError(f"Al paquete le faltan archivos: {sorted(faltan)}")


def construir(proyecto: Path, dist: Path, etiqueta: str | None) -> str:
    toml = tomllib.loads((proyecto / "pyproject.toml").read_text(encoding="utf-8"))
    version = toml["project"]["version"]
    if etiqueta is not None and etiqueta != f"v{version}":
        raise ValueError(f"La etiqueta {etiqueta} no es la de la versión {version} de pyproject.toml.")
    if not re.fullmatch(r"\d+\.\d+\.\d+(rc\d+)?", version):  # publicar.yml solo distingue los ensayos por «rc»
        raise ValueError(f"La versión {version} no es X.Y.Z ni X.Y.ZrcN.")
    if dist.exists() and any(dist.iterdir()):
        raise ValueError(f"{dist} no está vacía: podría publicarse algo de antes.")
    jobbot = distribution("jobbot")
    if etiqueta is not None:
        comprobar_origen(jobbot.read_text("direct_url.json"), toml["tool"]["jobbot-mcp"]["jobbot"])
    comprobar_dependencias(toml["project"]["dependencies"], jobbot.requires or [])

    dist.mkdir(parents=True, exist_ok=True)
    antes = Path.cwd()
    with tempfile.TemporaryDirectory() as carpeta:
        obra = Path(carpeta)
        for nombre in ("pyproject.toml", "README.md", "LICENSE"):
            shutil.copyfile(proyecto / nombre, obra / nombre)
        _copiar(proyecto / "jobbot_mcp", obra)
        _copiar(Path(importlib.util.find_spec("jobbot").submodule_search_locations[0]), obra)
        from setuptools import build_meta

        os.chdir(obra)
        try:
            build_meta.build_sdist(str(dist))
            build_meta.build_wheel(str(dist))
        finally:
            os.chdir(antes)
    comprobar_contenido(dist)
    return version


def main(args: list[str]) -> None:
    proyecto = Path.cwd()
    if args == ["--jobbot"]:
        fijo = tomllib.loads((proyecto / "pyproject.toml").read_text(encoding="utf-8"))["tool"]["jobbot-mcp"]["jobbot"]
        print(f"jobbot @ git+{fijo['git']}@{fijo['commit']}")
        return
    try:
        version = construir(proyecto, Path(args[0]).resolve(), args[1] if len(args) > 1 else None)
    except ValueError as ex:
        sys.exit(str(ex))
    print(f"Paquete correcto: {version}")


if __name__ == "__main__":
    main(sys.argv[1:])
