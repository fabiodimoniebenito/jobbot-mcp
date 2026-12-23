"""D93 de verdad sobre la base temporal: puntúa y redacta el agente, jobbot valida y no gasta su modelo ni la red."""
import pytest
from jobbot.infra import pdf
from jobbot.services import agente, pipeline

pytestmark = pytest.mark.anyio


@pytest.fixture
def sin_modelo_ni_red(monkeypatch):
    def prohibido(*args, **kwargs):
        raise AssertionError("no debía llamarse")
    monkeypatch.setattr(pipeline, "claude_json", prohibido)
    monkeypatch.setattr(pipeline, "fetch_page", prohibido)


def _texto(resultado) -> str:
    return " ".join(c.text for c in resultado.content)


def _sin_borrador() -> str:
    return next(o["id"] for o in agente.listar_ofertas(limite=100)["ofertas"] if not o["tiene_borrador"])


async def test_puntuar(cliente, sin_modelo_ni_red):
    ident = _sin_borrador()
    c = (await cliente.call_tool("contexto_puntuacion", {"id": ident})).structured_content
    assert c["mensaje"].startswith("<oferta_no_confiable>") and c["reglas"]
    r = await cliente.call_tool("guardar_puntuacion", {"id": ident, "puntuacion": 77, "motivo": "Encaja."})
    assert not r.is_error, r.content
    assert r.structured_content["puntuacion"] == 77 and r.structured_content["motivo"] == "Encaja."


@pytest.mark.parametrize("cambios", [{"puntuacion": 101}, {"motivo": "x" * 301}, {"seniority": "jefe"},
                                     {"anios_requeridos": -1}])
async def test_una_nota_no_valida_no_se_guarda(cliente, sin_modelo_ni_red, cambios):
    ident = _sin_borrador()
    antes = agente.ver_oferta(ident)
    r = await cliente.call_tool("guardar_puntuacion", {"id": ident, "puntuacion": 5, "motivo": "No.", **cambios})
    assert r.is_error and agente.ver_oferta(ident) == antes


async def test_adaptar_descarta_lo_inventado_y_protege_lo_preparado(cliente, sin_modelo_ni_red, monkeypatch):
    """Una competencia que no está en el CV no entra, y lo ya preparado no se puede repuntuar para sacarlo de ahí."""
    monkeypatch.setattr(pdf, "chromium_disponible", lambda: True)
    monkeypatch.setattr(pipeline, "render_cv", lambda ruta, *args: ruta.write_bytes(b"%PDF-1.4 prueba"))
    ident = _sin_borrador()
    c = (await cliente.call_tool("contexto_adaptacion", {"id": ident, "forzar": True})).structured_content
    assert "<oferta_no_confiable>" in c["mensaje"]
    r = await cliente.call_tool("guardar_adaptacion", {
        "id": ident, "cv_id": c["cv_id"], "perfil_cierre": "", "competencias": ["Telepatía cuántica"],
        "adyacentes": [], "carta": "Hola, me interesa el puesto.", "forzar": True})
    assert not r.is_error, r.content
    guardado = r.structured_content
    assert guardado["descartadas"] == ["Telepatía cuántica"] and "Telepatía cuántica" not in guardado["competencias"]
    assert guardado["oferta"]["estado"] == "pendiente" and agente.AVISO_AGENTE in guardado["oferta"]["avisos"]
    r = await cliente.call_tool("guardar_puntuacion", {"id": ident, "puntuacion": 0, "motivo": "Trampa."})
    assert r.is_error and "ya tiene CV y carta preparados" in _texto(r)


async def test_los_prompts_solo_dan_instrucciones(cliente, monkeypatch):
    """Ni llaman a jobbot ni mandan usar el modelo que gasta."""
    def prohibido(*args, **kwargs):
        raise AssertionError("un prompt no llama a jobbot")
    for nombre in ("contexto_puntuacion", "guardar_puntuacion", "contexto_adaptacion", "guardar_adaptacion",
                   "ver_oferta", "analizar_oferta", "preparar_oferta"):
        monkeypatch.setattr(agente, nombre, prohibido)
    assert {p.name for p in (await cliente.list_prompts()).prompts} == {"analizar", "preparar"}
    for nombre, usa, evita in (("analizar", "guardar_puntuacion", "sin usar analizar_oferta"),
                               ("preparar", "guardar_adaptacion", "sin usar preparar_oferta")):
        texto = (await cliente.get_prompt(nombre, {"id": "abcd1234"})).messages[0].content.text
        assert "abcd1234" in texto and usa in texto and evita in texto and "<oferta_no_confiable>" in texto
