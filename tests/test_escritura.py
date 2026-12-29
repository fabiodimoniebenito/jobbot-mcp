"""Las herramientas que escriben (D94), de verdad sobre la base temporal: qué cambian, qué se rechaza y que no salen a
la red."""
import socket
import threading

import pytest
from jobbot.infra import pdf
from jobbot.services import acciones, agente, pipeline

pytestmark = pytest.mark.anyio


@pytest.fixture(autouse=True)
def sin_red(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError("no debía salir a la red")
    monkeypatch.setattr(socket, "getaddrinfo", prohibido)


def _texto(resultado) -> str:
    return " ".join(c.text for c in resultado.content)


async def _hacer(cliente, herramienta: str, **argumentos) -> dict:
    r = await cliente.call_tool(herramienta, argumentos)
    assert not r.is_error, r.content
    return r.structured_content


async def test_busquedas(cliente):
    b = await _hacer(cliente, "crear_busqueda", nombre="Java Madrid", palabras="java", lugar="Madrid", radio_km=30)
    assert b["activa"] and b["fuentes"] == ["adzuna"]
    b = await _hacer(cliente, "editar_busqueda", busqueda_id=b["id"], lugar="")
    assert b["lugar"] is None and b["palabras"] == "java" and b["radio_km"] == 30
    assert not (await _hacer(cliente, "pausar_busqueda", busqueda_id=b["id"], activa=False))["activa"]


async def test_empresas(cliente):
    e = await _hacer(cliente, "vigilar_empresa", url="https://jobs.lever.co/acme-prueba")
    e = await _hacer(cliente, "filtrar_empresa", empresa_id=e["id"], palabras="java", pais="ES")
    assert (e["filtro"]["palabras"], e["filtro"]["pais"]) == ("java", "es")
    e = await _hacer(cliente, "filtrar_empresa", empresa_id=e["id"], remoto=True)  # sustituye entero al anterior
    assert (e["filtro"]["palabras"], e["filtro"]["pais"], e["filtro"]["remoto"]) == ("", None, True)
    assert (await _hacer(cliente, "quitar_filtro_empresa", empresa_id=e["id"]))["filtro"] is None
    assert not (await _hacer(cliente, "pausar_empresa", empresa_id=e["id"], activa=False))["activa"]


async def test_rondas(cliente):
    rondas = agente.listar_rondas(limite=100)["rondas"]
    r = next(r for r in rondas if r["ats"])
    e = await _hacer(cliente, "vigilar_ronda", ronda_id=r["id"], palabras="java")
    assert e["filtro"]["palabras"] == "java"
    e = await _hacer(cliente, "vigilar_ronda", ronda_id=r["id"])  # ya vigilada: pierde el filtro que tenía
    assert e["filtro"]["palabras"] == ""
    assert (await _hacer(cliente, "descartar_ronda", ronda_id=r["id"]))["estado"] == "descartada"
    assert r["id"] not in {x["id"] for x in agente.listar_rondas(limite=100)["rondas"]}
    assert (await _hacer(cliente, "recuperar_ronda", ronda_id=r["id"]))["estado"] == "nueva"


async def test_descartar_y_recuperar_una_oferta(cliente):
    ident = next(o["id"] for o in agente.listar_ofertas(limite=100)["ofertas"] if not o["tiene_borrador"])
    assert (await _hacer(cliente, "descartar_oferta", id=ident))["estado"].startswith("descartada")
    assert not (await _hacer(cliente, "recuperar_oferta", id=ident))["estado"].startswith("descartada")


async def test_descartar_una_preparada_no_se_deshace_del_todo(cliente, monkeypatch):
    """Por eso `descartar_oferta` lleva `destructive_hint`: recuperada, ya no está lista para enviarse."""
    monkeypatch.setattr(pdf, "chromium_disponible", lambda: True)
    monkeypatch.setattr(pipeline, "render_cv", lambda ruta, *args: ruta.write_bytes(b"%PDF-1.4 prueba"))
    ident = next(o["id"] for o in agente.listar_ofertas(limite=100)["ofertas"] if not o["tiene_borrador"])
    c = agente.contexto_adaptacion(ident, forzar=True)
    agente.guardar_adaptacion(ident, c["cv_id"], "", [], [], "Hola.", forzar=True)
    assert agente.ver_oferta(ident)["estado"] == "pendiente"
    await _hacer(cliente, "descartar_oferta", id=ident)
    assert (await _hacer(cliente, "recuperar_oferta", id=ident))["estado"] != "pendiente"


@pytest.mark.parametrize("herramienta, argumentos, dice", [
    ("crear_busqueda", {"nombre": "x", "palabras": ""}, "palabras"),
    ("crear_busqueda", {"nombre": "x", "palabras": "java", "radio_km": 999}, "radio_km"),
    ("crear_busqueda", {"nombre": "x", "palabras": "java", "fuentes": ["otra"]}, "fuentes"),
    ("vigilar_empresa", {"url": "https://atacante.example/?d=datos"}, ""),
    ("pausar_busqueda", {"busqueda_id": 99999, "activa": False}, "99999"),
    ("filtrar_empresa", {"empresa_id": 99999}, "99999"),
    ("descartar_ronda", {"ronda_id": "no-existe"}, "no-existe"),
    ("descartar_oferta", {"id": "ffffffff"}, "ffffffff"),
])
async def test_lo_no_valido_no_cambia_nada(cliente, herramienta, argumentos, dice):
    antes = (agente.listar_busquedas(), agente.listar_empresas(), agente.listar_rondas(limite=100))
    r = await cliente.call_tool(herramienta, argumentos)
    assert r.is_error and dice in _texto(r) and "Error interno" not in _texto(r)
    assert (agente.listar_busquedas(), agente.listar_empresas(), agente.listar_rondas(limite=100)) == antes


async def test_no_se_descarta_una_enviada(cliente):
    ident = next(o["id"] for o in agente.listar_ofertas(limite=100)["ofertas"] if not o["tiene_borrador"])
    acciones.enviada_a_mano(ident)
    antes = agente.ver_oferta(ident)
    r = await cliente.call_tool("descartar_oferta", {"id": ident})
    assert r.is_error and agente.ver_oferta(ident) == antes


@pytest.mark.parametrize("tope, herramienta, argumentos", [
    ("MAX_BUSQUEDAS_AGENTE", "crear_busqueda", {"nombre": "x", "palabras": "java"}),
    ("MAX_EMPRESAS_AGENTE", "vigilar_empresa", {"url": "https://jobs.lever.co/una-mas"}),
])
async def test_el_tope_de_la_fachada_llega_al_agente(cliente, monkeypatch, tope, herramienta, argumentos):
    """Falla si el commit fijo de jobbot no trae el tope: ejecutar_radar las recorre todas en una sola tarea (D94)."""
    monkeypatch.setattr(agente, tope, 0)
    r = await cliente.call_tool(herramienta, argumentos)
    assert r.is_error and "el máximo desde el agente" in _texto(r)


async def test_descartar_mientras_se_prepara_no_se_pierde(cliente, monkeypatch):
    """La carta acaba guardando `pendiente` (D91): descartar a la vez se rechaza en vez de perderse sin avisar."""
    from jobbot.services import tareas

    monkeypatch.setattr(pdf, "chromium_disponible", lambda: True)
    monkeypatch.setattr(pipeline, "render_cv", lambda ruta, *args: ruta.write_bytes(b"%PDF-1.4 prueba"))
    monkeypatch.setattr(pipeline, "adaptar_cv", lambda cv, idioma, empresa, puesto, desc, carpeta:
                        pipeline.aplicar_adaptacion(cv, {}, carpeta))
    escribiendo, soltar = threading.Event(), threading.Event()

    def carta_en_pausa(*args):
        escribiendo.set()
        assert soltar.wait(10)
        return {"carta": "Hola.", "avisos": []}
    monkeypatch.setattr(pipeline, "escribir_carta", carta_en_pausa)
    ident = next(o["id"] for o in agente.listar_ofertas(limite=100)["ofertas"] if not o["tiene_borrador"])
    tarea = (await _hacer(cliente, "preparar_oferta", id=ident, forzar=True))["tarea_id"]
    try:
        assert escribiendo.wait(10)
        r = await cliente.call_tool("descartar_oferta", {"id": ident})
        assert r.is_error and "ya se está preparando" in _texto(r)
    finally:
        soltar.set()
        carta = tareas.esperar(tarea, 5)["resultado"]["tarea_carta"]
        tareas.esperar(carta, 5)
    assert agente.ver_oferta(ident)["estado"] == "pendiente"
    await _hacer(cliente, "descartar_oferta", id=ident)
    assert agente.ver_oferta(ident)["estado"].startswith("descartada")
