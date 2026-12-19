"""Los errores de jobbot llegan al agente con su texto; los inesperados, sin datos internos."""
import pytest
from jobbot.services import agente

pytestmark = pytest.mark.anyio


def _texto(resultado) -> str:
    return " ".join(c.text for c in resultado.content)


async def test_un_valueerror_llega_con_su_texto(cliente, monkeypatch):
    def falla(*a, **k):
        raise ValueError("«limite» debe ser un número entre 1 y 100.")
    monkeypatch.setattr(agente, "listar_ofertas", falla)
    r = await cliente.call_tool("listar_ofertas", {"limite": 500})
    assert r.is_error and "debe ser un número entre 1 y 100" in _texto(r)


async def test_la_validacion_de_la_fachada_llega_al_agente(cliente):
    r = await cliente.call_tool("listar_ofertas", {"limite": 500})
    assert r.is_error and "limite" in _texto(r)


async def test_una_oferta_que_no_existe(cliente):
    r = await cliente.call_tool("ver_oferta", {"id": "ffffffff"})
    assert r.is_error and "ffffffff" in _texto(r)


async def test_un_fallo_inesperado_no_filtra_datos(cliente, monkeypatch, caplog):
    def revienta(*a, **k):
        raise RuntimeError(r"C:\Users\alguien\secreto: sk-ant-clave")
    monkeypatch.setattr(agente, "estado", revienta)
    r = await cliente.call_tool("estado", {})
    texto = _texto(r)
    assert r.is_error and "Error interno de jobbot" in texto
    assert "secreto" not in texto and "sk-ant" not in texto
    assert "secreto" in caplog.text  # la traza queda en el registro del servidor (stderr)


async def test_ver_tarea_no_ensena_tareas_de_la_web(cliente):
    """El scan de Gmail trae asuntos de tus correos: el agente no lo ve, ni sabe que existe (D92)."""
    from jobbot.services import tareas
    t = tareas.lanzar("gmail", lambda informar: informar("Correo 1 de 1: Asunto privado") or {"correos": 1})
    tareas.esperar(t, 5)
    r = await cliente.call_tool("ver_tarea", {"tarea_id": t})
    assert r.is_error and f"No existe la tarea {t}" in _texto(r) and "Asunto privado" not in _texto(r)
