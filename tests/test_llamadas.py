"""Cada herramienta llega a la función de la fachada que toca, con sus argumentos; y unas cuantas, de verdad sobre la
base temporal con las ofertas de la demo."""
import threading

import pytest
from jobbot.services import agente

pytestmark = pytest.mark.anyio

# herramienta -> (argumentos que manda el agente, argumentos que debe recibir la fachada)
LLAMADAS = {
    "estado": ({}, ((), {})),
    "listar_ofertas": ({"q": "java", "limite": 5},
                       ((), {"estado": None, "q": "java", "encaje": None, "activas": True, "orden": "encaje",
                             "limite": 5, "desplazamiento": 0})),
    "ver_oferta": ({"id": "abcd1234"}, (("abcd1234",), {})),
    "para_enviar": ({}, ((), {"limite": 50, "desplazamiento": 0})),
    "listar_busquedas": ({}, ((), {})),
    "listar_empresas": ({}, ((), {})),
    "listar_rondas": ({"etapa": "Seed"},
                      ((), {"etapa": "Seed", "pais": None, "q": None, "descartadas": False, "limite": 20,
                            "desplazamiento": 0})),
    "ver_tarea": ({"tarea_id": 7}, ((7,), {})),
    "ejecutar_busqueda": ({"busqueda_id": 3}, ((3,), {})),
    "ejecutar_radar": ({}, ((), {})),
    "ejecutar_empresa": ({"empresa_id": 4}, ((4,), {})),
    "sincronizar_semilla": ({}, ((), {})),
    "buscar_empleo_ronda": ({"ronda_id": "r-1"}, (("r-1",), {})),
    "analizar_oferta": ({"id": "abcd1234"}, (("abcd1234",), {})),
    "preparar_oferta": ({"id": "abcd1234", "cv_id": 2}, (("abcd1234",), {"cv_id": 2, "forzar": False})),
    "contexto_puntuacion": ({"id": "abcd1234"}, (("abcd1234",), {})),
    "guardar_puntuacion": ({"id": "abcd1234", "puntuacion": 80, "motivo": "Encaja."},
                           (("abcd1234", 80, "Encaja."), {"anios_requeridos": None, "seniority": "unknown"})),
    "contexto_adaptacion": ({"id": "abcd1234"}, (("abcd1234",), {"cv_id": None, "forzar": False})),
    "guardar_adaptacion": ({"id": "abcd1234", "cv_id": 1, "perfil_cierre": "Fin.", "competencias": ["Java"],
                            "adyacentes": [], "carta": "Hola."},
                           (("abcd1234", 1, "Fin.", ["Java"], [], "Hola."),
                            {"huecos": None, "avisos": None, "forzar": False})),
    "crear_busqueda": ({"nombre": "Java", "palabras": "java junior", "fuentes": ["jooble"]},
                       (("Java", "java junior"), {"pais": "es", "lugar": None, "radio_km": None, "remoto": False,
                                                  "fuentes": ["jooble"]})),
    "editar_busqueda": ({"busqueda_id": 3, "lugar": ""},
                        ((3,), {"nombre": None, "palabras": None, "pais": None, "lugar": "", "radio_km": None,
                                "remoto": None, "fuentes": None})),
    "pausar_busqueda": ({"busqueda_id": 3, "activa": False}, ((3, False), {})),
    "vigilar_empresa": ({"url": "https://jobs.lever.co/acme"}, (("https://jobs.lever.co/acme",), {"nombre": None})),
    "pausar_empresa": ({"empresa_id": 4, "activa": True}, ((4, True), {})),
    "filtrar_empresa": ({"empresa_id": 4, "palabras": "java"},
                        ((4,), {"palabras": "java", "pais": None, "remoto": False})),
    "quitar_filtro_empresa": ({"empresa_id": 4}, ((4,), {})),
    "vigilar_ronda": ({"ronda_id": "r-1", "pais": "es"},
                      (("r-1",), {"palabras": None, "pais": "es", "remoto": False})),
    "descartar_ronda": ({"ronda_id": "r-1"}, (("r-1",), {})),
    "recuperar_ronda": ({"ronda_id": "r-1"}, (("r-1",), {})),
    "listar_cvs": ({}, ((), {})),
    "texto_de_archivo": ({"ruta": "C:\\cv.pdf"}, (("C:\\cv.pdf",), {})),
    "importar_cv": ({"nombre": "CV", "datos": {"datos": {}}, "lectura": "ab"},
                    (("CV", {"datos": {}}, "ab"), {"idioma": "es"})),
    "revisar_cv": ({"cv_id": 2}, ((2,), {})),
    "confirmar_cv": ({"cv_id": 2, "huella": "abcdef12"}, ((2, "abcdef12"), {})),
    "descartar_oferta": ({"id": "abcd1234"}, (("abcd1234",), {})),
    "recuperar_oferta": ({"id": "abcd1234"}, (("abcd1234",), {})),
}

# lo mínimo que cumple el esquema de salida de cada una
RESPUESTAS = {
    "estado": {}, "listar_busquedas": [], "listar_empresas": [], "listar_rondas": {"total": 0, "rondas": []},
    "listar_ofertas": {"total": 0, "ofertas": []}, "para_enviar": {"total": 0, "ofertas": []},
    "ver_tarea": {"id": 7, "tipo": "radar", "estado": "hecha", "progreso": 100, "mensajes": [], "resultado": None,
                  "error": None},
    "listar_cvs": [], "texto_de_archivo": {"lectura": "ab", "texto": "", "reglas": ""},
    "importar_cv": {"cv_id": 2, "avisos": [], "huella": "abcdef12"},
    "revisar_cv": {"cv_id": 2, "nombre": "CV", "idioma": "es", "confirmado": False, "por_defecto": False, "datos": {},
                   "huella": "abcdef12"},
    "confirmar_cv": {"cv_id": 2, "nombre": "CV", "idioma": "es", "origen": "agente", "confirmado": True,
                     "por_defecto": False},
}


@pytest.mark.parametrize("herramienta", sorted(LLAMADAS))
async def test_cada_herramienta_llama_a_su_funcion(cliente, monkeypatch, herramienta):
    llamadas = []
    respuesta = RESPUESTAS.get(herramienta, {"tarea_id": 1})
    if herramienta in ("ver_oferta", "guardar_puntuacion", "guardar_adaptacion", "contexto_puntuacion",
                       "contexto_adaptacion", "descartar_oferta", "recuperar_oferta"):
        resumen = agente.listar_ofertas(limite=1)["ofertas"][0]
        oferta = agente.ver_oferta(resumen["id"])
        contexto = {"oferta": resumen, "cv_id": 1, "mensaje": "", "formato": {}}
        respuesta = {
            "guardar_adaptacion": {"oferta": oferta, "competencias": [], "adyacentes": [], "descartadas": [],
                                   "cierre_aceptado": True},
            "contexto_puntuacion": {**contexto, "reglas": ""},
            "contexto_adaptacion": {**contexto, "idioma_cv": "es", "cv": {}, "reglas_cv": "", "reglas_carta": "",
                                    "avisos": []},
        }.get(herramienta, oferta)

    def falsa(*args, **kwargs):
        llamadas.append((args, kwargs))
        return respuesta
    monkeypatch.setattr(agente, herramienta, falsa)
    argumentos, esperado = LLAMADAS[herramienta]
    r = await cliente.call_tool(herramienta, argumentos)
    assert not r.is_error, r.content
    assert llamadas == [esperado]


async def test_listar_y_ver_ofertas_de_verdad(cliente):
    r = await cliente.call_tool("listar_ofertas", {"limite": 3})
    pagina = r.structured_content
    assert pagina["total"] > 0 and len(pagina["ofertas"]) == 3
    detalle = (await cliente.call_tool("ver_oferta", {"id": pagina["ofertas"][0]["id"]})).structured_content
    assert detalle["descripcion_no_confiable"].startswith("<oferta_no_confiable>")
    assert (await cliente.call_tool("para_enviar", {})).structured_content["total"] >= 0


async def test_una_tarea_se_sigue_con_ver_tarea(cliente, monkeypatch):
    """La tarea vuelve al momento con su id; ver_tarea dice cuándo acaba."""
    seguir = threading.Event()
    monkeypatch.setattr(agente.radar, "ejecutar_activas", lambda informar: seguir.wait(5) and [])
    monkeypatch.setattr(agente.radar, "ubicar", lambda informar: None)
    tarea_id = (await cliente.call_tool("ejecutar_radar", {})).structured_content["tarea_id"]
    assert (await cliente.call_tool("ver_tarea", {"tarea_id": tarea_id})).structured_content["estado"] == "en_curso"
    seguir.set()
    from jobbot.services import tareas
    tareas.esperar(tarea_id, 5)
    assert (await cliente.call_tool("ver_tarea", {"tarea_id": tarea_id})).structured_content["estado"] == "hecha"
