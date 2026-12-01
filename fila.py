
import argparse

import boto3

ENDPOINT = "http://127.0.0.1:9324"
VISIBILITY_TIMEOUT = 15


def argumentos(descricao: str) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=descricao)
    parser.add_argument("--fila", default="guias", help="nome da fila (padrão: guias)")
    return parser.parse_args()


def cliente_sqs():
    return boto3.client(
        "sqs",
        endpoint_url=ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="x",
        aws_secret_access_key="x",
    )


def main() -> None:
    args = argumentos("Cria uma fila Standard no ElasticMQ local.")
    sqs = cliente_sqs()
    url = sqs.create_queue(
        QueueName=args.fila, Attributes={"VisibilityTimeout": str(VISIBILITY_TIMEOUT)}
    )["QueueUrl"]
    atributos = sqs.get_queue_attributes(
        QueueUrl=url, AttributeNames=["VisibilityTimeout", "FifoQueue"]
    )["Attributes"]
    print(f"Fila Standard: {url} | VisibilityTimeout={atributos['VisibilityTimeout']} s")


if __name__ == "__main__":
    main()
