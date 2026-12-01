# Rota Vital · Mensageria

Atividade Individual 2 de Infraestrutura de Software, ADS, CESAR School, 2026.2. Caminho A com **ElasticMQ local em Docker** e Python 3.12 com boto3. O produtor publica solicitações de guia de transporte, e cada consumidor gera a identificação da guia e confirma o pedido na fila.

## Como rodar no Windows

Abra o Docker Desktop e depois um PowerShell na pasta `mensageria`. Na primeira execução, prepare o ambiente Python fora da pasta do projeto e suba o ElasticMQ. Se o contêiner `rota-vital-mensageria` já estiver rodando, pule o `docker run`.

```powershell
$venv = Join-Path $env:LOCALAPPDATA 'RotaVitalMensageria\venv'
python -m venv $venv
& (Join-Path $venv 'Scripts\python.exe') -m pip install -r requirements.txt
docker run -d --rm --name rota-vital-mensageria -p 127.0.0.1:9324:9324 softwaremill/elasticmq-native
docker ps --filter name=rota-vital-mensageria
curl.exe -fsS http://127.0.0.1:9324/health
```

A resposta `OK` confirma que o endpoint está no ar. A criação da fila usa boto3 e exibe a URL e o `VisibilityTimeout` retornados pelo servidor. Todos os comandos abaixo partem da pasta `mensageria`.

Prepare cada terminal com os dois comandos abaixo.

```powershell
$p = Join-Path $env:LOCALAPPDATA 'RotaVitalMensageria\venv\Scripts\python.exe'
$env:PYTHONDONTWRITEBYTECODE = '1'
```

### Rodada 1 · Um consumidor

```powershell
# Terminal 1: criar a fila e iniciar o consumidor
& $p fila.py
& $p consumidor.py

# Terminal 2: publicar depois de aparecer AGUARDANDO
& $p produtor.py
```

Confira 20 linhas `ACK guia=...`. A mensagem inválida aparece como `SEM ACK`. Aguarde o mesmo `MessageId` com `ApproximateReceiveCount=2` e encerre o consumidor com **Ctrl+C**.

### Rodada 2 · Dois consumidores

```powershell
# Terminal 1
& $p fila.py --fila guias-dois
& $p consumidor.py --fila guias-dois

# Terminal 2
& $p consumidor.py --fila guias-dois

# Terminal 3, com os dois consumidores aguardando
& $p produtor.py --fila guias-dois
```

Use os PIDs para contar quantas guias cada processo confirmou. Compare o `MessageId`, a contagem e a hora nas duas falhas. A fila separada mantém a mensagem inválida da primeira rodada fora dessa observação. Para repetir, use um nome novo com `--fila` nos comandos da rodada.

Com o ElasticMQ rodando, execute os testes com `& $p -m unittest -v`. Ao terminar, use **Ctrl+C** nos consumidores e `docker stop rota-vital-mensageria` para parar a fila local.

## Respostas

1. **Por que confirmar depois de processar?** O `DeleteMessage` remove o pedido da fila. Se eu apagar antes e o processo cair durante a emissão, o pedido some e o hospital pode ficar sem guia. Confirmando depois da emissão, uma falha anterior à confirmação permite que o pedido volte à fila.
2. **Como o trabalho se dividiu? A ordem foi mantida?** Na primeira rodada, o PID 24200 confirmou as 20 guias. Na segunda, os PIDs 24172 e 21616 confirmaram 10 guias cada. Os horários mostram que a guia G-R-014 foi confirmada antes da G-R-013. A conclusão do trabalho pode ocorrer fora da ordem com consumidores concorrentes. O Amazon SQS Standard também preserva a ordem de entrega por melhor esforço. [Filas Standard no Amazon SQS](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues.html)
3. **Como tratar entregas duplicadas?** A fila Standard pode entregar o mesmo pedido mais de uma vez. Eu salvaria cada guia com uma chave única em `requisicaoId` e usaria uma gravação atômica: se a guia já existir, reaproveito o registro e confirmo a mensagem. Essa restrição funciona inclusive se dois consumidores tentarem emitir a mesma guia ao mesmo tempo. Nesta demonstração, a emissão gera o identificador no terminal.
4. **O que o visibility timeout fez? Para que serve a DLQ?** A mensagem sem `requisicaoId` falhou e ficou invisível após ser recebida. Na rodada com dois consumidores, a primeira tentativa apareceu às 22:38:31.622. O mesmo `MessageId` reapareceu às 22:38:46.641, cerca de 15 segundos depois, com `ApproximateReceiveCount` passando de 1 para 2. Uma DLQ recebe as mensagens que falham repetidamente, para investigar a causa e decidir se cabe reprocessá-las. [Visibility timeout](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-visibility-timeout.html) · [DLQ](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-dead-letter-queues.html)
5. **O que muda para o hospital?** No fluxo síncrono, o hospital aguarda a emissão e pode receber a guia na mesma resposta. Com a fila, recebe primeiro a confirmação de que o pedido foi aceito e consulta o resultado depois. Ganhamos absorção de picos, tentativas automáticas e capacidade de processar em paralelo. Perdemos a resposta imediata com a guia e precisamos acompanhar estados e lidar com falhas e duplicatas.

## Evidências

A pasta [evidencias](evidencias/) contém os logs da execução e as capturas de uma página local que exibiu as saídas dos comandos no navegador.

## Uso de IA

Usei o OpenAI Codex apenas para auxiliar na redação e na organização do README.
