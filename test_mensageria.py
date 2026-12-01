import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import uuid
from contextlib import ExitStack
from pathlib import Path

import boto3

PROJETO = Path(__file__).resolve().parent
ENDPOINT = "http://127.0.0.1:9324"


def comando(script, fila):
    return [sys.executable, "-u", script, "--fila", fila]


def executar(script, fila):
    return subprocess.check_output(
        comando(script, fila), cwd=PROJETO, text=True, timeout=10
    )


def esperar(condicao, segundos):
    limite = time.monotonic() + segundos
    while not condicao():
        if time.monotonic() >= limite:
            raise AssertionError("Tempo esgotado aguardando os logs da demonstração")
        time.sleep(0.1)


def parar(processo):
    processo.terminate()
    processo.wait(timeout=5)


class TestMensageria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sqs = boto3.client(
            "sqs", endpoint_url=ENDPOINT, region_name="us-east-1",
            aws_access_key_id="x", aws_secret_access_key="x",
        )

    def test_fila_standard_com_timeout_de_15_segundos(self):
        fila = "teste-guias-" + uuid.uuid4().hex
        executar("fila.py", fila)
        existentes = self.sqs.list_queues(QueueNamePrefix=fila).get("QueueUrls", [])
        self.assertEqual(len(existentes), 1, "fila.py deve criar a fila informada")
        url = existentes[0]
        self.addCleanup(self.sqs.delete_queue, QueueUrl=url)
        resposta = self.sqs.get_queue_attributes(
            QueueUrl=url, AttributeNames=["VisibilityTimeout", "FifoQueue"]
        )
        atributos = resposta["Attributes"]
        self.assertEqual(atributos["VisibilityTimeout"], "15")
        self.assertEqual(atributos.get("FifoQueue", "false"), "false")

    def test_dois_consumidores_confirmam_as_20_guias_e_reentregam_a_invalida(self):
        fila = "teste-guias-" + uuid.uuid4().hex
        executar("fila.py", fila)
        url = self.sqs.get_queue_url(QueueName=fila)["QueueUrl"]
        self.addCleanup(self.sqs.delete_queue, QueueUrl=url)

        with tempfile.TemporaryDirectory() as temporario, ExitStack() as contexto:
            caminhos = []
            for _ in range(2):
                caminho = Path(temporario) / f"consumidor-{len(caminhos)}.log"
                arquivo = contexto.enter_context(caminho.open("wb"))
                processo = subprocess.Popen(
                    comando("consumidor.py", fila), cwd=PROJETO,
                    stdout=arquivo, stderr=subprocess.STDOUT,
                    env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                )
                contexto.callback(parar, processo)
                caminhos.append(caminho)

            def ler_logs():
                return [caminho.read_text(encoding="utf-8") for caminho in caminhos]

            esperar(lambda: all("AGUARDANDO" in log for log in ler_logs()), 8)
            publicado = executar("produtor.py", fila)
            invalida = re.search(r"invalida MessageId=(\S+)", publicado)
            self.assertIsNotNone(invalida, publicado)
            esperar(lambda: "ApproximateReceiveCount=2" in "".join(ler_logs()), 25)
            logs = ler_logs()
            guias = [re.findall(r"ACK guia=(G-R-\d{3})", log) for log in logs]
            self.assertTrue(all(guias), logs)
            self.assertCountEqual(guias[0] + guias[1], [f"G-R-{n:03}" for n in range(1, 21)])
            falhas = re.findall(
                r"SEM ACK MessageId=(\S+) ApproximateReceiveCount=(\d+)", "".join(logs)
            )
            self.assertCountEqual(falhas, [(invalida[1], "1"), (invalida[1], "2")])
            atributos = self.sqs.get_queue_attributes(
                QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages",
                                               "ApproximateNumberOfMessagesNotVisible"]
            )["Attributes"]
            self.assertEqual(atributos["ApproximateNumberOfMessages"], "0")
            self.assertEqual(atributos["ApproximateNumberOfMessagesNotVisible"], "1")

    def test_produtor_publica_21_pedidos_e_identifica_a_invalida(self):
        fila = "teste-guias-" + uuid.uuid4().hex
        executar("fila.py", fila)
        url = self.sqs.get_queue_url(QueueName=fila)["QueueUrl"]
        self.addCleanup(self.sqs.delete_queue, QueueUrl=url)

        publicado = executar("produtor.py", fila)
        resposta = self.sqs.get_queue_attributes(
            QueueUrl=url, AttributeNames=["ApproximateNumberOfMessages"]
        )
        self.assertEqual(resposta["Attributes"]["ApproximateNumberOfMessages"], "21")
        self.assertRegex(publicado, r"invalida MessageId=\S+")


if __name__ == "__main__":
    unittest.main()
