# Pipeline da telemetria

`telemetria_planta.py` é um Lakeflow Declarative Pipeline serverless. O bundle passa o catálogo e o
schema por `configuration` (`catalogo`, `schema`).

| Tabela | O que é |
|---|---|
| `silver_telemetria_planta` | leituras sem duplicadas (o Zerobus entrega pelo menos uma vez) e classificadas pelos limites da `dim_tag` em normal, alerta ou crítico |
| `gold_tag_estado` | o último valor de cada tag, mantido por AUTO CDC |
| `gold_telemetria_minuto` | agregados por minuto para os gráficos |
| `gold_alarmes_planta` | as leituras em alerta ou críticas |

O pipeline é disparado (não contínuo): o app liga uma atualização quando alguém está com a tela
aberta, e ele desliga sozinho. Por isso o service principal do app precisa de `CAN_MANAGE` no
pipeline.

O Genie da Torre de Controle usa as tabelas gold; a primeira atualização tem de rodar antes de
criar o Genie (a tarefa `pipeline` do job faz isso).
