"""El arranque: contrato comprobado y stdout limpio para el protocolo, también por stdio de verdad."""
import os
import sys
import textwrap

import pytest
from jobbot.services import agente

from jobbot_mcp import CONTRATO
from jobbot_mcp import __main__ as arranque
from jobbot_mcp.__main__ import preparar


def test_con_otro_contrato_no_arranca(monkeypatch, capsys):
    monkeypatch.setattr(agente, "VERSION_CONTRATO", CONTRATO + 1)
    with pytest.raises(SystemExit) as salida:
        preparar()
    assert salida.value.code == 1
    capturado = capsys.readouterr()
    assert capturado.out == "" and f"versión {CONTRATO} del contrato" in capturado.err


def test_lo_que_se_imprime_al_preparar_va_a_stderr(monkeypatch, capsys):
    monkeypatch.setattr(agente, "arrancar", lambda: print("ruido de jobbot"))
    preparar()
    capturado = capsys.readouterr()
    assert capturado.out == "" and "ruido de jobbot" in capturado.err


def _entorno() -> dict:
    from jobbot import config
    return {**os.environ, "JOBBOT_DATA": str(config.DATA_DIR), "LLM_PROVIDER": "demo", "PYTHONIOENCODING": "utf-8"}


@pytest.mark.anyio
async def test_por_stdio_de_verdad(ofertas_demo):
    """Un proceso `py -m jobbot_mcp` como lo arranca un cliente: lista las herramientas y responde."""
    from mcp import Client, StdioServerParameters

    servidor = StdioServerParameters(command=sys.executable, args=["-m", "jobbot_mcp"], env=_entorno())
    async with Client(servidor) as c:
        assert "listar_ofertas" in {h.name for h in (await c.list_tools()).tools}
        r = await c.call_tool("estado", {})
        assert not r.is_error and "pasos" in r.structured_content


@pytest.mark.anyio
async def test_un_print_mientras_sirve_no_rompe_el_protocolo(ofertas_demo, tmp_path):
    """jobbot hace print en sus tareas: con el SDK sirviendo, eso va a stderr y el protocolo sigue."""
    from mcp import Client, StdioServerParameters

    guion = tmp_path / "servidor_ruidoso.py"
    guion.write_text(textwrap.dedent("""
        from jobbot_mcp.__main__ import preparar
        from jobbot_mcp.servidor import crear_servidor
        preparar()
        mcp = crear_servidor()

        @mcp.tool()
        def grita() -> str:
            print("ruido en stdout desde una herramienta")
            return "sigo"

        mcp.run("stdio")
    """), encoding="utf-8")
    servidor = StdioServerParameters(command=sys.executable, args=[str(guion)], env=_entorno())
    async with Client(servidor) as c:
        assert (await c.call_tool("grita", {})).content[0].text == "sigo"
        assert not (await c.call_tool("listar_ofertas", {"limite": 1})).is_error


def test_la_terminal_solo_ofrece_instalar_y_los_cvs(monkeypatch):
    """Órdenes fijas (D96): no es una puerta a los demás comandos de jobbot (review envía, scan lee el correo)."""
    ordenes = []
    monkeypatch.setattr(arranque.subprocess, "run",
                        lambda orden, **_: ordenes.append(orden[4:]) or arranque.subprocess.CompletedProcess(orden, 0))
    monkeypatch.setattr(arranque, "preparar", lambda: pytest.fail("no tiene que arrancar el servidor"))
    buenas = [["instalar"], ["instalar", "--si"], ["cvs"], ["cvs", "borrar", "2"]]
    malas = [["review"], ["scan"], ["instalar", "review"], ["cvs", "borrar"], ["cvs", "borrar", "--help"], ["web"]]
    for args in buenas + malas:
        monkeypatch.setattr(sys, "argv", ["jobbot-mcp", *args])
        with pytest.raises(SystemExit) as salida:
            arranque.main()
        assert salida.value.code == 0 if args in buenas else "Uso" in salida.value.code
    assert ordenes == buenas
