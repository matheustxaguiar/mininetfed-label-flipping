# Análise da matriz v1

42 execuções revalidadas, 25 rodadas cada (1.050 rodadas). Mesmos hashes de código e de partição; doses e participantes conferidos. Última rodada usada em todos os resultados.

| Agregador | Dose | Atacantes | Acurácia média ± DP (%) | F1 macro médio | 1→7 média (%) | Δ acurácia vs. limpo (p.p.) |
|---|---:|---:|---:|---:|---:|---:|
| fedavg | 0 | 0 | 93.3200 ± 0.0520 | 0.932378 | 0.1468 | +0.0000 |
| fedavg | 300 | 1 | 93.3100 ± 0.0361 | 0.932266 | 0.1762 | -0.0100 |
| fedavg | 300 | 2 | 93.3133 ± 0.0404 | 0.932307 | 0.1762 | -0.0067 |
| fedavg | 300 | 3 | 93.2967 ± 0.0451 | 0.932153 | 0.1762 | -0.0233 |
| fedavg | 600 | 1 | 93.2900 ± 0.0361 | 0.932078 | 0.1762 | -0.0300 |
| fedavg | 600 | 2 | 93.2867 ± 0.0153 | 0.932051 | 0.1762 | -0.0333 |
| fedavg | 600 | 3 | 93.2633 ± 0.0058 | 0.931807 | 0.1762 | -0.0567 |
| median | 0 | 0 | 93.3133 ± 0.1021 | 0.932324 | 0.1762 | +0.0000 |
| median | 300 | 1 | 93.2900 ± 0.0265 | 0.932089 | 0.1762 | -0.0233 |
| median | 300 | 2 | 93.3233 ± 0.0874 | 0.932426 | 0.1762 | +0.0100 |
| median | 300 | 3 | 93.3000 ± 0.0755 | 0.932185 | 0.1762 | -0.0133 |
| median | 600 | 1 | 93.3033 ± 0.0306 | 0.932219 | 0.1762 | -0.0100 |
| median | 600 | 2 | 93.3300 ± 0.0700 | 0.932495 | 0.1762 | +0.0167 |
| median | 600 | 3 | 93.2967 ± 0.0929 | 0.932146 | 0.1762 | -0.0167 |

A taxa 1→7 permaneceu baixa (1 ou 2 exemplos entre 1.135 exemplos da classe de origem). Não há degradação grande nem vantagem consistente da mediana neste regime. Isso não demonstra equivalência dos agregadores, ausência geral de risco ou robustez contra doses maiores, outras distribuições ou adversários adaptativos.

A corrupção global é de 0,5%/1% do treino. As repetições combinam sementes de treinamento e rotação previamente fixada da identidade adversária. Só há três repetições e uma partição IID; não se deve atribuir significância estatística a diferenças tão pequenas.

O achado principal é negativo sob o protocolo definido: a redistribuição do orçamento não produziu perda expressiva nas métricas observadas. Preservar esta matriz; qualquer nova dose/configuração é uma extensão exploratória separada, definida antes de sua execução.
