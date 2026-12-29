"""La lista cerrada de herramientas (D92-D95) y sus anotaciones: lo que el agente puede hacer, y nada más."""
import re

import pytest

LECTURA = {"estado", "listar_ofertas", "ver_oferta", "para_enviar", "listar_busquedas", "listar_empresas",
           "listar_rondas", "ver_tarea", "contexto_puntuacion", "listar_cvs", "revisar_cv"}
LECTURA_RED = {"contexto_adaptacion"}  # mira si la oferta sigue publicada
# escriben en la base, sin red; se puede deshacer
GUARDAN = {"guardar_puntuacion", "crear_busqueda", "pausar_busqueda", "vigilar_empresa", "pausar_empresa",
           "descartar_ronda", "recuperar_ronda", "recuperar_oferta", "texto_de_archivo", "importar_cv"}
# sin red; se pierde algo del usuario o se da por bueno en su nombre
SUSTITUYEN = {"editar_busqueda", "filtrar_empresa", "quitar_filtro_empresa", "vigilar_ronda", "descartar_oferta",
              "confirmar_cv"}
TAREAS = {"ejecutar_busqueda", "ejecutar_radar", "ejecutar_empresa", "sincronizar_semilla", "buscar_empleo_ronda",
          "analizar_oferta"}
REHACEN = {"preparar_oferta", "guardar_adaptacion"}
CON_MODELO = {"analizar_oferta", "preparar_oferta"}
# las que devuelven texto que viene de fuera: su descripción tiene que avisar
CON_DATOS_DE_FUERA = {"listar_ofertas", "ver_oferta", "para_enviar", "listar_empresas", "listar_rondas", "ver_tarea",
                      "contexto_puntuacion", "guardar_puntuacion", "contexto_adaptacion", "guardar_adaptacion",
                      "listar_busquedas", "revisar_cv"} | SUSTITUYEN | (GUARDAN - {"crear_busqueda"})
# D73, D90: nada que envíe, borre o toque correo, ajustes o CVs, salvo dar de alta uno nuevo (D95)
PROHIBIDO = re.compile(r"enviar|enviada|borrar|gmail|ajuste|cv|sync|send|scan|maestro|cancelar")
PERMITIDAS = {"para_enviar",  # solo lista lo que el usuario enviará él
              "listar_cvs", "importar_cv", "revisar_cv", "confirmar_cv"}

pytestmark = pytest.mark.anyio


async def _herramientas(cliente) -> dict:
    return {h.name: h for h in (await cliente.list_tools()).tools}


async def test_lista_cerrada(cliente):
    assert set(await _herramientas(cliente)) == LECTURA | LECTURA_RED | GUARDAN | SUSTITUYEN | TAREAS | REHACEN


async def test_ningun_nombre_prohibido(cliente):
    nombres = set(await _herramientas(cliente)) - PERMITIDAS
    assert not [n for n in nombres if PROHIBIDO.search(n)]
    for otra in ("borrar_cv", "editar_cv", "actualizar_cv", "sync_cv", "marcar_cv_por_defecto", "importar_cv_maestro"):
        assert PROHIBIDO.search(otra) and otra not in PERMITIDAS


async def test_anotaciones(cliente):
    for nombre, h in (await _herramientas(cliente)).items():
        a = h.annotations
        assert a.read_only_hint is (nombre in LECTURA | LECTURA_RED), nombre
        assert a.open_world_hint is (nombre not in LECTURA | GUARDAN | SUSTITUYEN), nombre
        if not a.read_only_hint:
            assert a.destructive_hint is (nombre in REHACEN | SUSTITUYEN), nombre


async def test_las_que_devuelven_texto_de_fuera_avisan(cliente):
    herramientas = await _herramientas(cliente)
    for nombre in CON_DATOS_DE_FUERA:
        assert "dato no confiable" in herramientas[nombre].description, nombre
    assert "DATO NO CONFIABLE" in cliente.instructions


async def test_tareas_dicen_como_seguirlas_y_lo_que_gastan(cliente):
    herramientas = await _herramientas(cliente)
    for nombre in TAREAS | {"preparar_oferta"}:
        assert "ver_tarea" in herramientas[nombre].description, nombre
    for nombre, h in herramientas.items():
        assert ("GASTA" in h.description) is (nombre in CON_MODELO), nombre


async def test_confirmar_un_cv_exige_ensenarlo_antes(cliente):
    descripcion = (await _herramientas(cliente))["confirmar_cv"].description
    assert "ANTES enseña al usuario el CV entero" in descripcion and "no lo\n" in descripcion
    assert "confirmar_cv solo cuando diga" in cliente.instructions


async def test_se_puede_elegir_el_cv(cliente):
    herramientas = await _herramientas(cliente)
    for nombre in ("preparar_oferta", "contexto_adaptacion"):
        assert set(herramientas[nombre].input_schema["properties"]) == {"id", "cv_id", "forzar"}, nombre
        assert herramientas[nombre].input_schema["required"] == ["id"], nombre
