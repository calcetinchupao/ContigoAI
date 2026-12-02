# ContigoAI EFT: implementación y ejecución

Actualización del 30 de noviembre de 2026. Sustituye el inventario inicial de pendientes.

## Implementado

- Notebook `notebooks/ContigoAI_EFT.ipynb` autocontenido: código de los módulos,
  recursos web, seis documentos del corpus, pruebas, instalación y demostración.
- Recuperación de fuentes internas/externas; grafo LangGraph, consulta, escritura,
  memoria por sesión y replanificación demostrados dentro del notebook.
- Clasificación equivalente con/sin tildes, mayúsculas y acentos Unicode descompuestos.
  Se conserva la ñ y el mensaje original. El protocolo usa la misma detección que el agente.
- Registro de códigos HTTP del LLM y categorías de fallos de transporte, sin persistir
  claves, prompts, cuerpos HTTP ni textos de excepciones.
- Filtro de lote en resumen, trazas, exportaciones y dashboard; permite comparar
  evaluaciones sin mezclar los lotes anteriores y posteriores al cambio.
- Evaluador EFT con los mismos 42 turnos de EP3, identificación del código,
  versiones, resumen JSON y salida distinta de cero ante desaciertos.
- Lanzadores `INICIAR_EFT.bat` y `EVALUAR_EFT.bat`.

## Notebook

Abrir el `.ipynb` en Jupyter o subirlo a Colab y ejecutar las celdas en orden.
El notebook conserva salidas de una ejecución local verificada con TF-IDF y LLM simulado.
No se ha verificado dentro del servicio remoto de Colab.

La primera celda define `USAR_LLM_REAL=False` y `MODO_EMBEDDINGS='tfidf'`.
El modo simulado solo reemplaza el texto generado; las decisiones del grafo,
recuperación, SQLite, API y métricas son reales. Para el proveedor real, cambiar
`USAR_LLM_REAL=True`; la clave se obtiene del entorno o se solicita con entrada oculta.

Para recuperación semántica usar `MODO_EMBEDDINGS='fastembed'`; requiere descargar
el modelo. TF-IDF es un respaldo léxico y no demuestra equivalencia semántica.
El notebook comprueba qué motor arrancó. Reiniciar el kernel antes de cambiar el motor
o volver a ejecutar todo evita mezclar módulos, índices y memorias de distintas corridas.

Cada ejecución crea su propio directorio temporal. El ZIP exportado contiene código,
corpus y evidencia sintética, excluyendo credenciales y bases de conversaciones.
Guardar el notebook y descargar el ZIP antes de cerrar una sesión temporal de Colab.

## Aplicación local y pruebas

Desde la raíz de ContigoAI:

```powershell
python -m pip install -r requirements.txt
python pruebas/test_eft.py
python pruebas/test_ep3.py
python pruebas/run_evidencia_eft.py --sin-llm
python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

El chat usa el proveedor de `.env`; la evaluación `--sin-llm` no cambia esa configuración.
Si falta el índice del chat, construirlo con `python src/ingesta.py` usando el motor
configurado para la memoria existente. No reutilizar una base poblada con otro motor.

Para evaluar al proveedor: `python pruebas/run_evidencia_eft.py --con-llm`.
Envía solo casos sintéticos y consume cuota. Los JSON se guardan en
`pruebas/evidencia/eft/`; conservan el origen real/simulado y un fallo controlado separado.
La evaluación usa TF-IDF y memoria temporal; la memoria semántica se comprueba aparte
con `python pruebas/test_ep2.py` y FastEmbed.

El runner debe ejecutarse como proceso nuevo. Dentro de un notebook, usar el comando
en un subproceso como hace el notebook entregado; no importar el runner después de
cargar módulos con otro índice o motor.

En `/observabilidad`, seleccionar el origen y pegar el identificador en **Lote**.
El filtro se aplica también al CSV y JSON. Los códigos HTTP aparecen en el resumen
y el JSON de la traza. Los registros antiguos no incluyen ese desglose.

## Verificación

- Notebook: todas las celdas de código ejecutadas sin errores en un kernel Jupyter nuevo.
- Suite EFT: 10 pruebas, con variantes Unicode, prioridad del riesgo, regresiones neutras,
  errores permanentes/transitorios, timeouts, privacidad y aislamiento de lotes.
- Suite EP3: 18 pruebas de API, métricas, concurrencia, acceso, borrado y continuidad.
- Suite EP2: 6 pruebas con FastEmbed local, incluido el caso de recuperación semántica.
- Pipeline EP1: 6 escenarios y recuperación de fuentes.
- Dashboard: filtro de origen/lote y presentación de métricas revisados en el navegador.
- Los resultados por ejecución real/simulada quedan en los JSON de EFT; no sustituirlos
  por cifras de documentos antiguos.

## Límites y entrega académica restante

La normalización no convierte el clasificador en un modelo semántico: sigue usando
reglas y puede equivocarse con negaciones, citas y paráfrasis. Los 42 casos no acreditan
calidad clínica, empatía, factualidad del texto ni cobertura exhaustiva del lenguaje.
El número de reintentos puede variar con la carga/cuota; registrar su causa no elimina
los límites del proveedor ni demuestra una mejora de latencia por sí solo.

El proyecto sigue siendo una demo local: la memoria contiene texto, no hay autorización
por usuario para publicar el servicio, y el monitor se protege por acceso local o token.
La aplicación no debe presentarse como validada para producción o atención clínica.

Según la pauta conservada en `docs/pautas/EFT_ISY0101_Estudiante.pdf`, quedan el informe
académico PDF, la validación del caso organizacional y la defensa individual. El equipo
debe completar sus propias justificaciones, conclusiones y reflexiones y declarar el
uso de IA. La EFT no fija el límite de cinco páginas de las entregas anteriores.

Para regenerar el notebook tras cambios: `python pruebas/crear_notebook_eft.py`.
Esto reconstruye el código incluido y limpia las salidas anteriores; volver a ejecutarlo
antes de entregar una versión actualizada.
