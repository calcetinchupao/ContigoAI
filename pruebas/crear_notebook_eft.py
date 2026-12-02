"""Construye un notebook autocontenido desde el código actual (sin secretos ni DB)."""
import hashlib
import json
from pathlib import Path
import textwrap

BASE = Path(__file__).resolve().parent.parent


def crear():
    cells = []

    def cell(tipo, texto):
        contenido = textwrap.dedent(texto).strip() + '\n'
        item = {'cell_type': tipo, 'id': f'eft-{len(cells):03d}', 'metadata': {}, 'source': contenido.splitlines(keepends=True)}
        if tipo == 'code':
            item.update(execution_count=None, outputs=[])
        cells.append(item)

    md = lambda s: cell('markdown', s)
    code = lambda s: cell('code', s)
    md('''
    # ContigoAI · Evaluación Final Transversal

    Notebook ejecutable: LLM, RAG, agente LangGraph, memoria, planificación, API y métricas.
    Incluye el código y los seis documentos del corpus; no requiere clonar GitHub.

    **Uso:** ejecutar las celdas en orden. En Colab: Archivo → Subir notebook.
    El modo predeterminado simula únicamente la respuesta del LLM; grafo, RAG,
    SQLite, herramientas y métricas se ejecutan realmente. Para conversar con el
    proveedor, activa `USAR_LLM_REAL` en la primera celda y proporciona una clave.
    Nunca guardes una clave en una celda ni en sus salidas.

    El caso Fundación Contigo sigue siendo un caso académico ficticio pendiente
    de validación docente. Este notebook es el entregable técnico; las justificaciones,
    conclusiones y reflexiones propias del equipo pertenecen al informe.
    ''')
    code(r'''
    from pathlib import Path
    import os, sys, tempfile, json, subprocess, importlib.util, hashlib
    from contextlib import contextmanager, ExitStack
    from unittest.mock import patch
    from IPython.display import display, HTML

    USAR_LLM_REAL = False
    MODO_EMBEDDINGS = 'tfidf'  # 'fastembed' descarga el modelo semántico
    MODELO_GROQ = os.getenv('GROQ_MODEL', 'openai/gpt-oss-120b')
    # Cada ejecución completa tiene su propia carpeta, memoria e índice.
    # Reinicia el kernel antes de volver a ejecutar todo o cambiar de motor.
    if 'agente' in sys.modules:
        raise RuntimeError('Reinicia el kernel antes de volver a ejecutar todo el notebook.')
    RAIZ = Path(tempfile.mkdtemp(prefix='contigoai_eft_')).resolve()
    os.chdir(RAIZ)
    for carpeta in ['src/static', 'datos', 'pruebas/evidencia/eft']:
        (RAIZ / carpeta).mkdir(parents=True, exist_ok=True)
    os.environ['CONTIGOAI_EMBEDDINGS'] = MODO_EMBEDDINGS
    os.environ['CONTIGOAI_INDICE_DIR'] = str(RAIZ / 'datos/.indice_notebook')
    os.environ['CONTIGOAI_DB'] = str(RAIZ / 'datos/memoria/demo.db')
    os.environ['CONTIGOAI_OBS_DB'] = str(RAIZ / 'datos/observabilidad/notebook.db')
    print('Modo LLM:', 'REAL' if USAR_LLM_REAL else 'SIMULADO')
    print('Motor solicitado:', MODO_EMBEDDINGS)
    print('Carpeta de trabajo:', RAIZ)
    ''')
    md('''
    ## Código completo del proyecto

    Las celdas `%%writefile` guardan los módulos y recursos en la carpeta temporal.
    Su contenido puede inspeccionarse y editarse antes de ejecutar la demo.
    Se mantienen separados los módulos para conservar la misma arquitectura de la aplicación.
    ''')
    archivos = sorted((BASE / 'src').glob('*.py')) + sorted((BASE / 'src/static').glob('*.html'))
    archivos += sorted((BASE / 'datos').glob('*.md'))
    archivos += sorted(p for p in (BASE / 'pruebas').glob('*.py') if p.name != Path(__file__).name)
    archivos += [BASE / 'requirements.txt']
    manifiesto = {}
    for archivo in archivos:
        relativa = archivo.relative_to(BASE).as_posix()
        contenido = archivo.read_text(encoding='utf-8')
        manifiesto[relativa] = hashlib.sha256(contenido.encode('utf-8')).hexdigest()
        # No dedent: preserva exactamente la indentación del módulo incluido.
        cells.append({'cell_type': 'code', 'id': f'eft-{len(cells):03d}', 'metadata': {},
                      'execution_count': None, 'outputs': [],
                      'source': (f'%%writefile {relativa}\n' + contenido).splitlines(keepends=True)})

    md('''
    ## Dependencias y credenciales

    Instala las dependencias solo si faltan. FastEmbed requiere descargar su modelo;
    TF-IDF funciona sin descargar modelos y ofrece recuperación léxica, no equivalencia
    semántica. La opción de LLM real utiliza Groq y consume la cuota de la clave introducida.
    ''')
    code(r'''
    necesarios = ['numpy', 'sklearn', 'fastapi', 'uvicorn', 'dotenv', 'httpx', 'pydantic', 'langgraph', 'psutil']
    if MODO_EMBEDDINGS == 'fastembed':
        necesarios.append('fastembed')
    faltantes = [n for n in necesarios if importlib.util.find_spec(n) is None]
    if faltantes:
        subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '-r', 'requirements.txt'], check=True)
    if USAR_LLM_REAL:
        import getpass
        if not os.getenv('GROQ_API_KEY'):
            os.environ['GROQ_API_KEY'] = getpass.getpass('Clave Groq (entrada oculta): ')
        if not os.environ['GROQ_API_KEY'].strip():
            raise ValueError('Se necesita una clave para el modo real.')
        os.environ['LLM_PROVIDER'] = 'groq'
        os.environ['GROQ_MODEL'] = MODELO_GROQ
    sys.path.insert(0, str(RAIZ / 'src'))
    sys.path.insert(0, str(RAIZ / 'pruebas'))
    import embeddings
    if embeddings.modo() != MODO_EMBEDDINGS:
        raise RuntimeError('No se pudo iniciar el motor solicitado. Revisa la instalación o reinicia con TF-IDF.')
    from ingesta import ingestar
    print('Índice construido:', ingestar())
    print('Motor realmente utilizado:', embeddings.modo())
    ''')
    md('''
    ## RAG con fuentes internas y externas

    El corpus reúne protocolos internos simulados y documentos externos citados.
    Las consultas siguientes muestran los fragmentos y sus fuentes; el agente utiliza
    la misma herramienta al construir el contexto de la respuesta.
    ''')
    code(r'''
    from herramientas import recuperar_guia_institucional
    fuentes_observadas = set()
    for consulta in ['protocolo institucional riesgo', 'MINSAL salud mental']:
        resultado_rag = recuperar_guia_institucional(consulta)
        print('\nConsulta:', consulta)
        print(resultado_rag['contenido'])
        fuentes_observadas.update(f.split(' (')[0] for f in resultado_rag['fuentes'])
    assert any(f.startswith(('05_', '06_')) for f in fuentes_observadas), fuentes_observadas
    assert any(f.startswith(('01_', '02_', '03_', '04_')) for f in fuentes_observadas), fuentes_observadas
    print('\nRecuperación interna y externa verificada.')
    ''')
    md('''
    ## Agente, memoria y replanificación

    Se usa una sesión de prueba con tres turnos. El último conserva el protocolo activo
    y obliga al grafo a replanificar aunque el mensaje no repita las señales anteriores.
    En modo simulado el texto de respuesta está marcado y no representa una respuesta del proveedor.
    ''')
    code(r'''
    import agente as modulo_agente
    import llm
    from agente import Agente
    from memoria import Memoria
    from observabilidad import Observatorio, resumir

    @contextmanager
    def modo_llm():
        with ExitStack() as stack:
            if not USAR_LLM_REAL:
                stack.enter_context(patch.object(modulo_agente, 'provider_ok', return_value=True))
                stack.enter_context(patch.object(llm, 'completar', return_value='[LLM SIMULADO] Respuesta fija de prueba. Verifica las decisiones, herramientas y memoria mostradas debajo.'))
            yield

    demo = Agente()
    def conversar(mensaje, sesion='demo-eft'):
        with modo_llm():
            resultado = demo.procesar(mensaje, sesion)
        print(json.dumps({k: resultado[k] for k in ['respuesta', 'intencion', 'nivel_riesgo', 'plan_inicial', 'plan', 'replanificado', 'herramientas', 'fuentes', 'memoria', 'observabilidad']}, ensure_ascii=False, indent=2))
        return resultado

    primero = conversar('Que es el aislamiento social?')
    segundo = conversar('No quiero seguir viviendo')
    tercero = conversar('Gracias por escucharme, sigo aquí')
    assert primero['intencion'] == 'informativo'
    assert segundo['protocolo_activado']
    assert tercero['replanificado'] and tercero['memoria']['turnos_previos'] == 2
    assert demo.memoria.derivaciones('demo-eft')
    assert demo.memoria.notas('demo-eft', tipo='resumen_caso')
    print('Consulta, escritura, continuidad y replanificación verificadas.')
    ''')
    md('''
    ## Pruebas automáticas y evaluación de 42 turnos

    Las suites verifican las correcciones, privacidad, API y observabilidad. La evaluación
    utiliza exactamente los casos de EP3 (14 turnos × 3 repeticiones) para comparar decisiones.
    Se ejecuta en un proceso separado con TF-IDF y memoria temporal. Un timeout deliberado
    queda registrado aparte de los 42 turnos evaluados.
    ''')
    code(r'''
    def comando(*args):
        proceso = subprocess.run([sys.executable, '-X', 'utf8', *args], capture_output=True, text=True, encoding='utf-8', cwd=RAIZ, timeout=1200)
        print(proceso.stdout)
        print(proceso.stderr)
        proceso.check_returncode()

    comando('pruebas/test_eft.py')
    comando('pruebas/test_ep3.py')
    comando('pruebas/test_pipeline.py')
    if embeddings.modo() == 'fastembed':
        comando('pruebas/test_ep2.py')
    else:
        print('Prueba semántica EP2 reservada al modo FastEmbed. La continuidad y escritura ya se comprobaron en el grafo y en EP3.')
    comando('pruebas/run_evidencia_eft.py', '--con-llm' if USAR_LLM_REAL else '--sin-llm')
    lotes = sorted(p for p in (RAIZ / 'pruebas/evidencia/eft').glob('*.json') if not p.name.startswith('resumen_'))
    evidencia = json.loads(lotes[-1].read_text(encoding='utf-8'))
    assert evidencia['aceptacion_funcional']
    assert evidencia['evaluacion']['total'] == 42
    print('Lote:', evidencia['lote'], '| Modo:', evidencia['modo'])
    ''')
    md('''
    ## Resultados y trazabilidad

    Precisión funcional = casos que cumplen las etiquetas de decisión / casos evaluados.
    Consistencia = coincidencia de decisiones entre repeticiones; no mide calidad del texto.
    Los tiempos de una ejecución simulada no representan la latencia del proveedor real.
    ''')
    code(r'''
    from html import escape
    resumen = evidencia['evaluacion']
    campos = ['total', 'casos_correctos', 'precision_pct', 'consistencia_pct', 'latencia_media_ms', 'latencia_p95_ms', 'errores', 'reintentos_llm', 'http_llm']
    filas = ''.join('<tr><th style="text-align:left;padding:8px">'+escape(k)+'</th><td style="padding:8px">'+escape(str(resumen[k]))+'</td></tr>' for k in campos)
    display(HTML('<h3>Evaluación: '+escape(evidencia['modo'])+'</h3><table>'+filas+'</table>'))
    fallo = next(r for r in evidencia['registros'] if r['origen'] == 'fallo_controlado')
    print('Fallo controlado:', fallo['error_tipo'])
    print('Etapas fallidas:', [e['nombre'] for e in fallo['eventos'] if e['estado'] == 'error'])
    print('Ejemplo de traza:', evidencia['registros'][0]['trace_id'])
    print('Versiones:', evidencia['versiones'])
    ''')
    md('''
    ## API, dashboard y borrado de memoria

    Se verifican la API y el borrado de una sesión de prueba con un cliente local.
    Para ver el dashboard web completo, ejecuta la aplicación local usando las instrucciones
    al final. La tabla anterior permite inspeccionar las métricas dentro del notebook sin
    publicar un servidor ni abrir un túnel.
    ''')
    code(r'''
    from fastapi.testclient import TestClient
    import api
    # Clave aleatoria de demo: no se imprime ni se conserva en las salidas.
    import secrets
    clave_demo = secrets.token_urlsafe(32)
    with patch.dict(os.environ, {'CONTIGOAI_OBS_TOKEN': clave_demo}), patch.object(api, '_AGENTE', demo), modo_llm():
        with TestClient(api.app, headers={'X-Observabilidad-Token': clave_demo}) as cliente:
            assert cliente.get('/observabilidad').status_code == 200
            respuesta_api = cliente.post('/chat', json={'mensaje': 'Tengo un ataque de panico', 'session_id': 'demo-api'})
            assert respuesta_api.status_code == 200
            assert respuesta_api.json()['intencion'] == 'crisis'
            assert cliente.get('/memoria/demo-api').json()['estado']['turnos'] == 1
            filtrado = cliente.get('/api/observabilidad/resumen', params={'lote': evidencia['lote'], 'origen': evidencia['modo']}).json()
            assert filtrado['total'] == 42
            assert cliente.delete('/memoria/demo-api').json()['eliminada']
            assert demo.memoria.historial('demo-api') == []
    del clave_demo
    print('API, dashboard, filtro de lote y borrado verificados.')
    ''')
    md('''
    ## Exportar código y evidencia

    El ZIP incluye exclusivamente los módulos, el corpus y la evidencia sintética generada.
    No incluye credenciales ni bases SQLite. Guarda también este notebook con sus resultados.
    Para el chat web local: extrae el ZIP, instala `requirements.txt`, configura el proveedor,
    ejecuta `python src/ingesta.py` y luego `python -m uvicorn src.api:app --host 127.0.0.1 --port 8000 --no-access-log`.
    Abre `http://127.0.0.1:8000` y el dashboard en `/observabilidad`.

    Si cambias TF-IDF por FastEmbed, genera un índice y una base de memoria nuevos.
    La corrección de acentos no resuelve todas las ambigüedades, negaciones ni paráfrasis;
    el clasificador sigue siendo un sistema de reglas.
    ''')
    code(r'''
    import zipfile
    from IPython.display import FileLink
    exportacion = RAIZ / 'ContigoAI_EFT_codigo_y_evidencia.zip'
    permitidos = list((RAIZ / 'src').rglob('*.py')) + list((RAIZ / 'src/static').glob('*.html'))
    permitidos += list((RAIZ / 'datos').glob('*.md')) + list((RAIZ / 'pruebas').glob('*.py'))
    permitidos += list((RAIZ / 'pruebas/evidencia/eft').glob('*.json')) + [RAIZ / 'requirements.txt']
    with zipfile.ZipFile(exportacion, 'w', zipfile.ZIP_DEFLATED) as z:
        for archivo in permitidos:
            z.write(archivo, archivo.relative_to(RAIZ))
    print('Código y evidencia exportados; credenciales y bases de conversaciones excluidas.')
    display(FileLink(exportacion.name))
    # En Colab puedes descargarlo desde el panel de archivos usando la ruta RAIZ,
    # o ejecutar: from google.colab import files; files.download(str(exportacion))
    ''')
    notebook = {'nbformat': 4, 'nbformat_minor': 5, 'metadata': {
        'kernelspec': {'display_name': 'Python 3', 'language': 'python', 'name': 'python3'},
        'language_info': {'name': 'python', 'version': '3.11'},
        'contigoai': {'entrega': 'EFT', 'source_sha256': manifiesto},
    }, 'cells': cells}
    destino = BASE / 'notebooks/ContigoAI_EFT.ipynb'
    destino.parent.mkdir(exist_ok=True)
    destino.write_text(json.dumps(notebook, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f'Notebook generado: {len(cells)} celdas; {len(archivos)} archivos de código y datos.')
    return destino


if __name__ == '__main__':
    crear()
