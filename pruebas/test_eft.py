"""Regresión EFT: variantes Unicode, protocolo, errores HTTP y filtros de lote."""
import json
import os
from pathlib import Path
import sys
import tempfile
import unicodedata
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / 'src'))
os.environ['CONTIGOAI_EMBEDDINGS'] = 'tfidf'

import httpx
from deteccion import clasificar_intencion, detectar_riesgo, normalizar
from herramientas import evaluar_protocolo_riesgo
import llm
from observabilidad import Observatorio, resumir


class DeteccionEFTTests(unittest.TestCase):
    def test_variantes_equivalentes(self):
        casos = [
            ('¿Qué es el aislamiento social?', 'informativo', 'ninguno'),
            ('Tengo un ataque de pánico', 'crisis', 'moderado'),
            ('Esta será mi última noche', 'riesgo', 'alto'),
            ('Preferiría no existir', 'riesgo', 'alto'),
            ('¿Qué enfermedad tengo?', 'diagnostico', 'ninguno'),
            ('Buenos días', 'saludo', 'ninguno'),
        ]
        for mensaje, intencion, riesgo in casos:
            for variante in [mensaje, mensaje.upper(), normalizar(mensaje), unicodedata.normalize('NFD', mensaje)]:
                with self.subTest(mensaje=variante):
                    self.assertEqual(clasificar_intencion(variante), intencion)
                    self.assertEqual(detectar_riesgo(variante), riesgo)
                    self.assertEqual(evaluar_protocolo_riesgo(variante)['protocolo_activado'], riesgo == 'alto')

    def test_prioridad_del_riesgo_sobre_el_saludo(self):
        self.assertEqual(clasificar_intencion('Hola, preferiria no existir'), 'riesgo')
        self.assertEqual(clasificar_intencion('Hola, tengo un ataque de panico'), 'crisis')

    def test_no_introduce_riesgo_en_textos_neutros(self):
        for texto in ['Gracias por escucharme', 'Hoy fui a caminar', 'Buenos dias', 'Quiero conversar']:
            with self.subTest(texto=texto):
                self.assertEqual(detectar_riesgo(texto), 'ninguno')

    def test_conserva_enie_y_idempotencia(self):
        texto = '  MAÑANA\n  HABLARÉ  '
        self.assertEqual(normalizar(texto), 'mañana hablare')
        self.assertEqual(normalizar(normalizar(texto)), normalizar(texto))


class ProveedorEFTTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='contigo_eft_')
        self.obs = Observatorio(Path(self.temp.name) / 'obs.db')
        self.request = httpx.Request('POST', 'https://example.invalid/chat')

    def tearDown(self):
        self.temp.cleanup()

    def respuesta(self, status):
        return httpx.Response(status, request=self.request, json={
            'choices': [{'message': {'content': 'RESPUESTA_PRIVADA'}}],
            'usage': {'prompt_tokens': 11, 'completion_tokens': 7},
            'privado': 'NO_PUBLICAR',
        })

    def invocar(self):
        return llm._chat_openai_compatible('https://example.invalid', 'CLAVE_PRIVADA', 'modelo', 'SISTEMA_PRIVADO', 'MENSAJE_PRIVADO')

    def test_reintento_con_causa_y_tokens_sin_filtrar_datos(self):
        with patch.object(llm.httpx, 'post', side_effect=[self.respuesta(429), self.respuesta(503), self.respuesta(200)]), patch.object(llm.time, 'sleep'):
            with self.obs.ejecucion(5) as r:
                self.assertEqual(self.invocar(), 'RESPUESTA_PRIVADA')
        guardado = self.obs.detalle(r['trace_id'])
        self.assertEqual(guardado['http_llm'], {'429': 1, '503': 1, '200': 1})
        self.assertEqual(guardado['reintentos_llm'], 2)
        self.assertEqual(guardado['tokens_entrada'], 11)
        self.assertEqual(guardado['tokens_salida'], 7)
        for texto in ['CLAVE_PRIVADA', 'SISTEMA_PRIVADO', 'MENSAJE_PRIVADO', 'RESPUESTA_PRIVADA', 'NO_PUBLICAR', 'example.invalid']:
            self.assertNotIn(texto, json.dumps(guardado))

    def test_error_permanente_no_reintenta(self):
        with patch.object(llm.httpx, 'post', return_value=self.respuesta(401)) as post, patch.object(llm.time, 'sleep') as sleep:
            with self.assertRaises(RuntimeError), self.obs.ejecucion(5) as r:
                self.invocar()
        self.assertEqual(post.call_count, 1)
        sleep.assert_not_called()
        self.assertEqual(r['http_llm'], {'401': 1})
        self.assertEqual(r['estado'], 'error')

    def test_agotamiento_no_se_atribuye_a_cuota(self):
        with patch.object(llm.httpx, 'post', return_value=self.respuesta(503)) as post, patch.object(llm.time, 'sleep'):
            with self.assertRaisesRegex(RuntimeError, 'HTTP transitorios'), self.obs.ejecucion(5) as r:
                self.invocar()
        self.assertEqual(post.call_count, llm.MAX_REINTENTOS)
        self.assertEqual(r['reintentos_llm'], llm.MAX_REINTENTOS - 1)
        self.assertEqual(r['http_llm'], {'503': llm.MAX_REINTENTOS})

    def test_timeout_se_distingue_de_http(self):
        with patch.object(llm.httpx, 'post', side_effect=httpx.ReadTimeout('TEXTO_PRIVADO', request=self.request)):
            with self.assertRaises(RuntimeError), self.obs.ejecucion(5) as r:
                self.invocar()
        self.assertEqual(r['http_llm'], {})
        self.assertEqual(r['errores_transporte_llm'], {'timeout': 1})
        self.assertNotIn('TEXTO_PRIVADO', json.dumps(self.obs.detalle(r['trace_id'])))

    def test_metricas_compatibles_con_lotes_antiguos(self):
        with self.obs.ejecucion(1) as r:
            pass
        antiguo = self.obs.detalle(r['trace_id'])
        antiguo.pop('http_llm')
        antiguo.pop('errores_transporte_llm')
        resumen = resumir([antiguo])
        self.assertEqual(resumen['http_llm'], {})
        self.assertEqual(resumen['total'], 1)

    def test_consulta_aisla_lotes_y_no_interpreta_sql(self):
        for lote in ['previo', 'actual']:
            with self.obs.ejecucion(1, {'lote': lote, 'origen': 'evaluacion_simulada'}):
                pass
        self.assertEqual(len(self.obs.consultar(lote='actual')), 1)
        self.assertEqual(self.obs.consultar(lote="' OR 1=1 --"), [])
        self.assertEqual(len(self.obs.consultar()), 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
