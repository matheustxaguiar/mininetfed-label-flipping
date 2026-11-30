# Caso de uso MNIST - dose controlada e agregação

Implementação da matriz científica concluída: MNIST IID,8clientes, ataque1→7, doses globais300/600,1/2/3atacantes, FedAvg/mediana e três repetições,25rodadas por execução. São42execuções/1050rodadas, incluindo controles limpos.

Collapse e random-wrong também foram implementados e validados funcionalmente; não compõem a comparação principal de eficácia.

Consulte o README principal do repositório público para instalação portátil e exemplos: https://github.com/matheustxaguiar/mininetfed-label-flipping

- prepare_data.py: download comSHA-256 e partições exatas/disjuntas.
- client_code/attacks.py e attack_plan.py: corrupção de treino, dose global e auditoria.
- server/aggregation.py: mediana por coordenada; mnist_server.py escolhe a regra real.
- experiment.py e run_attacks.py: execução e matriz predefinida.
- validar_p0.py e analisar_matriz.py: integridade, última rodada, CSVs e figuras.
- tests/:26testes de software, distintos da evidência de rede.

O teste permanece limpo e o arquivo de dados não é modificado. A análise principal usa a última rodada, não o melhor checkpoint do teste. Não confundir proporção de atacantes com taxa global de corrupção. ATAQUES_E_MEDIANA.md documenta o histórico da implementação local.
