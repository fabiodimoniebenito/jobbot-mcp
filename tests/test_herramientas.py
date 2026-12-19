"""La lista cerrada de herramientas de M1 (D92) y sus anotaciones: lo que el agente puede hacer, y nada más."""
import re

import pytest

LECTURA = {"estado", "listar_ofertas", "ver_oferta", "para_enviar", "listar_busquedas", "listar_empresas",
           "listar_rondas", "ver_tarea"}
TAREAS = {"ejecutar_busqueda", "ejecutar_radar", "ejecutar_empresa", "sincronizar_semilla", "buscar_empleo_ronda",
          "analizar_oferta"}
REHACEN = {"preparar_oferta"}
# las que devuelven texto que viene de fuera: su descripción tiene que avisar
CON_DATOS_DE_FUERA = {"listar_ofertas", "ver_oferta", "para_enviar", "listar_empresas", "listar_rondas", "ver_tarea"}
# D73, D90: nada que envíe, borre o toque correo, ajustes o CVs
PROHIBIDO = re.compile(r"enviar|enviada|borrar|gmail|ajuste|cv|sync|send|scan|maestro|cancelar")

pytestmark = pytest.mark.anyio


async def _herramientas(cliente) -> dict:
    return {h.name: h for h in (await cliente.list_tools()).tools}


async def test_lista_cerrada(cliente):
    assert set(await _herramientas(cliente)) == LECTURA | TAREAS | REHACEN


async def test_ningun_nombre_prohibido(cliente):
    nombres = set(await _herramientas(cliente)) - {"para_enviar"}  # solo lista lo que el usuario enviará él
    assert not [n for n in nombres if PROHIBIDO.search(n)]


async def test_anotaciones(cliente):
    for nombre, h in (await _herramientas(cliente)).items():
        a = h.annotations
        if nombre in LECTURA:
            assert a.read_only_hint is True, nombre
        else:
            assert a.read_only_hint is False and a.open_world_hint is True, nombre
            assert a.destructive_hint is (nombre in REHACEN), nombre


async def test_las_que_devuelven_texto_de_fuera_avisan(cliente):
    herramientas = await _herramientas(cliente)
    for nombre in CON_DATOS_DE_FUERA:
        assert "dato no confiable" in herramientas[nombre].description, nombre
    assert "DATO NO CONFIABLE" in cliente.instructions


async def test_tareas_dicen_como_seguirlas_y_lo_que_gastan(cliente):
    herramientas = await _herramientas(cliente)
    for nombre in TAREAS | REHACEN:
        assert "ver_tarea" in herramientas[nombre].description, nombre
    for nombre in ("analizar_oferta", "preparar_oferta"):
        assert "GASTA" in herramientas[nombre].description, nombre


async def test_preparar_sin_cv_id(cliente):
    """Hasta M2 no hay herramientas de CVs: siempre con el CV predeterminado."""
    esquema = (await _herramientas(cliente))["preparar_oferta"].input_schema
    assert set(esquema["properties"]) == {"id", "forzar"}
