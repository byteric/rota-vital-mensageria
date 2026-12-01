
import json

from fila import argumentos, cliente_sqs


def main() -> None:
    args = argumentos("Publica 20 pedidos válidos e um inválido.")
    sqs = cliente_sqs()
    url = sqs.get_queue_url(QueueName=args.fila)["QueueUrl"]

    for numero in range(1, 21):
        pedido = {"requisicaoId": f"R-{numero:03}", "hospital": "H-Recife"}
        sqs.send_message(QueueUrl=url, MessageBody=json.dumps(pedido))

    resposta = sqs.send_message(
        QueueUrl=url, MessageBody=json.dumps({"hospital": "H-Recife"})
    )
    print(f"Fila {args.fila}: 21 mensagens enviadas (20 validas + 1 invalida)")
    print(f"Mensagem invalida MessageId={resposta['MessageId']}")


if __name__ == "__main__":
    main()
