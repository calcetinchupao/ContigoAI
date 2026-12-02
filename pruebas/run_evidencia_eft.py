"""Evaluación EFT comparable con EP3: mismos 42 turnos, evidencia y versión del código.

python pruebas/run_evidencia_eft.py --sin-llm
python pruebas/run_evidencia_eft.py --con-llm
"""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / 'pruebas'))
from run_evidencia_ep3 import ejecutar as evaluar


def ejecutar(con_llm=False, repeticiones=3):
    carpeta = BASE / 'pruebas' / 'evidencia' / 'eft'
    resultado = evaluar(repeticiones=repeticiones, con_llm=con_llm, carpeta=carpeta)
    resultado['entrega'] = 'EFT'
    resultado['codigo_sha256'] = {
        p.relative_to(BASE).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted((BASE / 'src').rglob('*')) if p.suffix in {'.py', '.html'}
    }
    resultado['versiones'] = {n: version(n) for n in ['langgraph', 'fastapi', 'httpx', 'numpy', 'scikit-learn']}
    resultado['python'] = sys.version.split()[0]
    anterior = BASE / 'pruebas' / 'evidencia' / 'ep3' / '20261124T002134Z-7f3f1c.json'
    if anterior.exists():
        previo = json.loads(anterior.read_text(encoding='utf-8'))
        resultado['referencia_anterior'] = {
            'lote': previo['lote'], 'modo': previo['modo'],
            'precision_pct': previo['evaluacion']['precision_pct'],
            'latencia_media_ms': previo['evaluacion']['latencia_media_ms'],
            'reintentos_llm': previo['evaluacion']['reintentos_llm'],
            'nota': 'Mismos casos funcionales. No comparar latencias entre LLM simulado y real; el entorno y la carga pueden cambiar.',
        }
    actual = resultado['evaluacion']
    resultado['aceptacion_funcional'] = actual['casos_correctos'] == actual['casos_evaluados'] and actual['errores'] == 0
    archivo = carpeta / (resultado['lote'] + '.json')
    archivo.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding='utf-8')
    resumen = {
        'lote': resultado['lote'], 'modo': resultado['modo'], 'embeddings': resultado['embeddings'],
        'correctos': actual['casos_correctos'], 'total': actual['casos_evaluados'],
        'precision_pct': actual['precision_pct'], 'consistencia_pct': actual['consistencia_pct'],
        'latencia_media_ms': actual['latencia_media_ms'], 'latencia_p95_ms': actual['latencia_p95_ms'],
        'reintentos_llm': actual['reintentos_llm'], 'http_llm': actual['http_llm'],
        'aceptacion_funcional': resultado['aceptacion_funcional'],
        'alcance': 'Decisiones del agente en casos sintéticos; no evalúa calidad clínica ni semántica del texto.',
    }
    (carpeta / ('resumen_' + resultado['lote'] + '.json')).write_text(json.dumps(resumen, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(resumen, ensure_ascii=False, indent=2))
    return resultado


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modo = parser.add_mutually_exclusive_group()
    modo.add_argument('--con-llm', action='store_true')
    modo.add_argument('--sin-llm', action='store_true')
    parser.add_argument('--repeticiones', type=int, default=3, choices=range(2, 11))
    args = parser.parse_args()
    resultado = ejecutar(args.con_llm, args.repeticiones)
    sys.exit(0 if resultado['aceptacion_funcional'] else 1)
