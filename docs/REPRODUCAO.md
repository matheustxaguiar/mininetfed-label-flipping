# Protocolo e critérios de reprodução

## Matriz pré-definida

- MNIST oficial, split60.000/10.000, IID estratificado, semente de partição42.
- Oito clientes, All, FedAvg ponderado por amostras versus mediana por coordenada dos modelos, um voto por cliente. Para N par, média dos dois valores centrais.
- MLP784–128ReLU–10, softmax, entropia cruzada, SGD0,05, lote128, uma época local,25rodadas.
- Ataque1→7, doses globais300/600,1/2/3adversários, três sementes de treino42/43/44 e ataque2026 separado dos lotes.
- IDs adversários: deslocamento3×(seed−42), IDs consecutivos módulo8. A rotação acompanha a semente; dispersão entre repetições inclui treinamento e identidade do atacante, não partições independentes.
- 36runs atacadas +6controles =42. Ordem embaralhada com seed20261129.
- Mesmo par origem/destino, sem busca retrospectiva da confusão mais afetada. Doses menores no mesmo cliente são subconjuntos das maiores; distribuir o ataque muda a identidade dos exemplos em partições disjuntas.

## Dois níveis de reprodução

1. **Análise das evidências publicadas:** scripts/reproduzir_resultados.py recalcula acurácia/F1 a partir de matrizes, confirma25rodadas×42runs, participantes, doses e resumos publicados. Não abre rede, não baixa MNIST e não verifica pesos não distribuídos.
2. **Reexecução da emulação:** instalar dependências, executar smoke/pilot8/matrix e analisar o novo batch. validar_p0.py confere hashes dos datasets, auditorias locais, respostas, última rodada e checkpoints. analisar_matriz.py compara condições com o protocolo e verifica mesmos hashes de código/partição na bateria.

O protocolo usa última rodada, não o checkpoint escolhido por melhor F1 no teste. A taxa1→7 é C[1,7]/sum(C[1,:]); inclui todo o teste da classe1. Reportar erro do controle limpo e diferenças pareadas. Barras das figuras de diferenças são desvio-padrão amostral entre três diferenças, não intervalo de confiança.

A bateria histórica registrada é batch-matrix-20261130T023532944368Z. Diretórios locais absolutos foram removidos das configurações públicas; valores de métricas e hashes foram preservados. Não publicar caches, ambientes virtuais, credenciais ou outros arquivos da máquina do autor.

## Dependências e limitações

third_party/PROVENANCE.json informa URL e commit-base de MininetFed, Containernet e Mininet-WiFi, bem como hashes das cópias e patches locais. Os snapshots incluem correções já existentes no ambiente que executou a matriz. Não são novas contribuições atribuídas ao autor nem substituem créditos upstream.

O projeto demanda Linux com sessão gráfica e privilégios de rede. Executar somente uma bateria de cada vez. O launcher interrompe na primeira falha e preserva run/logs; uma nova chamada não é retomada automática da anterior. Não apagar falhas nem selecionar apenas resultados favoráveis. Registrar condições adicionais como extensões separadas, sem substituir silenciosamente a matriz v1.

A instalação do sistema em uma máquina limpa e a reexecução completa em outro host não foram concluídas nesta preparação. Os testes locais e a reprodução offline podem ser executados sem repetir42runs. O pico de memória e a versão efetiva de NumPy de cada imagem histórica não foram registrados; não há garantia de igualdade bit a bit entre hosts.
