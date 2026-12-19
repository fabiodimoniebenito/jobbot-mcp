---
name: revision-seguridad
description: Revisa la seguridad de los cambios de jobbot-mcp antes de darlos por buenos. Úsala al terminar cualquier cambio que toque herramientas, sus descripciones o anotaciones, el arranque, la traducción de errores o las dependencias.
---

Revisa los cambios sin commit (o los de esta rama frente a `main`) como si quisieras colarte en jobbot a través del
MCP. Lee también el código de la fachada `jobbot.services.agente` al que llama cada herramienta. No corrijas nada hasta
que yo lo diga. Las reglas de referencia están en la sección «Seguridad» del `CLAUDE.md`.

Los atacantes que cuentan: quien escribe el texto de una oferta, una página de empleo, una ronda o el nombre de una
empresa (y engaña al agente), el propio agente equivocado, y un paquete de dependencias que no es el que parece.

Responde a cada pregunta con sí, no o no comprobado, y con archivo y línea:

1. ¿Hay alguna herramienta nueva o cambiada que envíe, marque como enviada, borre, toque Gmail, Ajustes o los hechos
   del CV, o que llame a algo de jobbot que no sea `jobbot.services.agente`?
2. ¿Tiene cada herramienta las anotaciones correctas (`read_only_hint`, `open_world_hint`, `destructive_hint`) y dice
   su descripción qué gasta (modelo, claves de fuentes, red)?
3. ¿Puede el agente hacer gastar al usuario (modelo, PDF, tareas, peticiones a otras webs) sin límite o sin que la
   descripción lo avise? ¿Pasa todo lo que cuesta por las tareas y el tope de la fachada?
4. ¿Llega alguna clave, el contenido de `.env`, rutas internas, trazas o datos del CV real al agente (resultado o
   error), a stdout o al repositorio?
5. ¿Hay alguna entrada nueva que no valide la fachada (tipo, valores, tamaño), o lógica propia que la duplique o se la
   salte?
6. ¿Devuelve alguna herramienta texto de fuera sin que la descripción o las instrucciones del servidor digan que es
   dato no confiable? ¿Se ha quitado algún envoltorio `<oferta_no_confiable>`?
7. ¿Puede algo escribir en stdout y romper el protocolo (un `print`, un log, una librería)?
8. ¿Se ha añadido alguna dependencia? ¿Existe en el registro, es la correcta, hace falta y va con hashes?
9. ¿Se ha quitado o relajado alguna comprobación o test que ya existía (lista cerrada de herramientas, solo la
   fachada, contrato, errores genéricos)?

Para cada "sí", escribe los pasos para aprovecharlo. Para cada protección que des por buena, enseña el test ejecutado y
su resultado (por ejemplo: herramienta prohibida → falla `test_herramientas`, import de otro módulo → falla
`test_solo_fachada`, error interno → mensaje genérico, contrato distinto → no arranca). Lo que no hayas ejecutado es
"no comprobado".

Termina con una línea: APTO o NO APTO. Si queda algún punto grave sin comprobar, es NO APTO.
