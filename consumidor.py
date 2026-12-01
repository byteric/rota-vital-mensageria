
import json
import os
import time
from datetime import datetime

from botocore.exceptions import BotoCoreError, ClientError

from fila import argumentos, cliente_sqs


def registrar(texto: str) -> None:
    hora = datetime.now().isoformat(timespec="milliseconds").split("T")[1]
    print(f"{hora} PID={os.getpid()} {texto}", flush=True)


def gerar_guia(corpo: str) -> str:
    pedido = json.loads(corpo)
    if not isinstance(pedido, dict):
        raise ValueError("o pedido precisa ser um objeto JSON")
    requisicao = pedido.get("requisicaoId")
    if not isinstance(requisicao, str) or not requisicao.strip():
        raise ValueError("requisicaoId ausente ou invalido")

    # Simula o tempo de emissão da guia para observar consumidores concorrentes.
    time.sleep(0.2)
    return f"G-{requisicao} hospital={pedido.get('hospital', '-')}"


def main() -> None:
    args = argumentos("Gera guias e confirma somente os pedidos processados.")
    sqs = cliente_sqs()
    url = sqs.get_queue_url(QueueName=args.fila)["QueueUrl"]
    registrar(f"AGUARDANDO fila={args.fila}")

    try:
        while True:
            resposta = sqs.receive_message(
                QueueUrl=url,
                MaxNumberOfMessages=1,
                WaitTimeSeconds=10,
                MessageSystemAttributeNames=["ApproximateReceiveCount"],
            )
            for mensagem in resposta.get("Messages", []):
                mensagem_id = mensagem["MessageId"]
                tentativa = mensagem["Attributes"]["ApproximateReceiveCount"]
                try:
                    guia = gerar_guia(mensagem["Body"])
                    sqs.delete_message(QueueUrl=url, ReceiptHandle=mensagem["ReceiptHandle"])
                except (ValueError, BotoCoreError, ClientError) as erro:
                    registrar(
                        f"SEM ACK MessageId={mensagem_id} "
                        f"ApproximateReceiveCount={tentativa} motivo={erro}"
                    )
                else:
                    registrar(f"ACK guia={guia} tentativa={tentativa}")
    except KeyboardInterrupt:
        registrar("ENCERRADO")


if __name__ == "__main__":
    main()
