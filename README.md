# Label-flipping com dose controlada na MininetFed 2.0

Artefato do trabalho de **Matheus Teixeira de Aguiar — Universidade Federal do Espírito Santo (UFES)**, disciplina Segurança em Computação, 2026.

**Pergunta:** mantendo constante o número total de rótulos adulterados, como distribuir a corrupção entre clientes afeta o ataque direcionado e a comparação entre FedAvg e mediana por coordenada?

O repositório contém código-fonte, dependências utilizadas, testes, instruções de reprodução, exemplos, evidências das 42 execuções e o manuscrito em LaTeX/PDF. As três regras disponíveis são `targeted` (1→7), `collapse` (0→1 e demais→0) e `random-wrong` (classe sempre diferente). **A matriz científica compara somente targeted**; collapse e random-wrong entram na validação funcional.

## Resultados principais e limites

Foram executadas **42 condições × 25 rodadas = 1.050 rodadas**: MNIST IID, oito clientes, participação integral, doses globais 300/600, 1/2/3 atacantes, FedAvg/mediana e três repetições, incluindo controles limpos. Maior queda média de acurácia contra controle pareado: **0,0567 ponto percentual**. Nos ataques, ocorreram dois erros 1→7 entre 1.135 testes da classe de origem; controles já apresentavam um ou dois. Não se estabeleceu superioridade uniforme da mediana, equivalência entre agregadores ou robustez geral ao envenenamento.

As doses equivalem a 0,5%/1% do treino total e a 4,45%/8,90% dos exemplos da classe 1. Três repetições e uma partição IID limitam a generalização. Reproduzir as estatísticas não é o mesmo que executar novamente a emulação. O manuscrito apresenta o estudo experimental concluído e suas limitações.

## Começar: reproduzir tabelas e figuras sem Docker

Requer Python 3.10–3.12, ambiente virtual e internet para instalar NumPy/Matplotlib. Não precisa baixar MNIST, executar rede ou ter sudo.

```bash
git clone https://github.com/matheustxaguiar/mininetfed-label-flipping.git
cd mininetfed-label-flipping
python3 -m venv .venv-analysis
.venv-analysis/bin/python -m pip install -r requirements-analysis.txt
.venv-analysis/bin/python scripts/reproduzir_resultados.py
```

Saídas em `resultados/reproduzidos/`: estatísticas recalculadas e figuras. O script verifica as **1.050 matrizes de confusão**, doses auditadas e regras de agregação e compara os valores com o resumo publicado, com tolerância numérica explícita. Ele **não** revalida checkpoints que não estão no Git; seus hashes originais estão disponíveis para referência.

## Instalação para repetir a emulação

A emulação requer **Linux, sessão gráfica com DISPLAY, xterm, Docker, Open vSwitch, Mininet e privilégios sudo**. Não é um programa nativo de Windows/macOS. O experimento foi executado com Python3.12.3, DockerEngine29.8.1 e OVS3.3.9. Veja o inventário e as limitações em `resultados/AMBIENTE_CONSOLIDADO.json`.

Em Ubuntu24.04 ou ambiente compatível, instale as dependências do sistema:

```bash
sudo apt update
sudo apt install git python3-venv python3-pip python3-dev build-essential \
  mininet openvswitch-switch docker.io xterm xauth iproute2 iputils-ping \
  net-tools psmisc ethtool socat iw wireless-tools
sudo systemctl enable --now docker openvswitch-switch
bash scripts/instalar.sh
bash scripts/testar.sh
```

O script cria `.venv` com acesso aos pacotes de sistema, instala `requirements.txt`, registra Containernet/Mininet-WiFi no ambiente por um arquivo `.pth` e instala a MininetFed de `third_party/`. Isso evita sobrescrever o comando de sistema `mn`. O uso de `--system-site-packages` permite acessar o Mininet instalado via apt. As dependências de rede usadas no notebook tinham mudanças locais; por isso, **não basta instalar apenas o upstream atual da MininetFed**. Os snapshots e patches preservam essa configuração. Mininet-WiFi é dependência importada pelo Containernet deste ambiente, embora a topologia deste estudo seja cabeada.

A suíte esperada contém **26 testes**. A cópia portátil passou pelos26testes e pela importação dos três snapshots; as1.050matrizes publicadas foram recalculadas e conferidas; a instalação completa dos pacotes do sistema e a emulação em uma segunda máquina ainda precisam ser verificadas. Versões de sistema e BLAS podem gerar diferenças numéricas pequenas; não se promete identidade bit a bit. A versão efetiva de NumPy dos contêineres não foi inventariada durante a matriz: o requisito do cliente é `numpy>=1.26,<3`.

## Exemplos de execução

Execute primeiro o teste reduzido e depois o piloto:

```bash
# 4 clientes, 4.000/1.000 exemplos, 8 runs de 2 rodadas.
bash implementacao/EXECUTAR_ATAQUES.sh smoke

# 8 clientes, MNIST completo, 4 runs de 2 rodadas.
bash implementacao/EXECUTAR_ATAQUES.sh pilot8

# Comparação principal: 42 runs de 25 rodadas, em ordem previamente fixada.
bash implementacao/EXECUTAR_ATAQUES.sh matrix
```

A matriz demorou cerca de42min **somando tempos antes da limpeza**, sem todos os intervalos do launcher; reserve aproximadamente uma hora ou mais conforme seu hardware. Pastas têm IDs novos e falhas são preservadas. Para fonte maior nos terminais: `MNIST_TERMINAL_FONT_SIZE=14 bash implementacao/EXECUTAR_ATAQUES.sh smoke`. Os terminais dos nós podem permanecer abertos após terminar; conferir a mensagem de conclusão no terminal principal.

Exemplo de planejamento de um ataque, sem sudo ou Docker, após preparar os dados:

```bash
.venv/bin/python implementacao/MNIST/prepare_data.py --download \
  --output implementacao/MNIST/prepared/seed42-n8-exact --clients 8 --seed 42
.venv/bin/python implementacao/MNIST/experiment.py \
  --data-dir implementacao/MNIST/prepared/seed42-n8-exact \
  --attack targeted --attackers client0 client1 client2 --poison-budget 600 \
  --aggregation median --dry-run
```

`--poison-budget` é o total **global**, dividido entre atacantes. Doses impossíveis geram erro antes da rede. Sem esse argumento, o ataque altera todos os elegíveis. O teste permanece limpo. `--dry-run` apenas verifica o plano, sem treinar.

## Dataset

MNIST: 60.000 imagens de treino e10.000 de teste. O download é feito por `prepare_data.py` a partir do arquivo usado pelo Keras:

- URL: https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz
- SHA-256: `731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1`
- Referência original: http://yann.lecun.com/exdb/mnist/

O dataset não é versionado: o script baixa, verifica checksum e prepara partições estratificadas disjuntas, com índices e hashes. Se o arquivo já existir, utilize `--source /caminho/mnist.npz`. Não se incluem os PDFs de terceiros da bibliografia.

## Analisar novamente uma nova bateria

Depois de completar `matrix`, substitua o ID abaixo pelo diretório mostrado na mensagem final:

```bash
.venv/bin/python implementacao/MNIST/analisar_matriz.py \
  implementacao/MNIST/reports/batch-matrix-ID \
  --output resultados/nova-matriz
```

Esse caminho confere os datasets e checkpoints presentes na máquina, gera CSVs e atualiza figuras em `artigo/figures/`. Para apenas reproduzir o que está publicado, use o script offline do primeiro exemplo. Consulte [docs/REPRODUCAO.md](docs/REPRODUCAO.md) para detalhes do desenho e critérios de validação.

## Organização

| Pasta | Conteúdo |
|---|---|
| `implementacao/MNIST/` | Modelo, cliente, servidor, ataques, agregadores, preparação, validadores e testes |
| `scripts/` | Instalação, testes, reprodução offline, compilação e publicação |
| `third_party/` | Snapshots de dependências, licenças, commits-base e patches locais |
| `resultados/matriz-v1/` | Evidências compactas das42runs, CSVs, estatísticas e figuras |
| `artigo/` | Fonte LaTeX, referências e figuras próprias |
| `pdf/` | Manuscrito compilado |
| `docs/` | Protocolo e critérios de reprodução |

Dados baixados, partições preparadas, novos runs, ambientes virtuais e caches não entram no Git. Os checkpoints originais não são incluídos por padrão; conservam-se hashes, resultados e comandos que os regeneram. Configurações históricas tiveram apenas caminhos pessoais substituídos por marcadores; os nomes dos runs, contagens, métricas e hashes científicos foram preservados. O inventário `AMBIENTE_CONSOLIDADO.json` documenta as versões efetivamente registradas e as não medidas.

## Artigo e licença

[Artigo atualizado - 14 páginas](pdf/Artigo_MininetFed2_Atualizado.pdf) e [fonte LaTeX](artigo/main.tex). Para recompilar com Tectonic ou TeXLive/BibTeX:

```bash
bash scripts/compilar_artigo.sh
```

Código sob MIT; componentes de terceiros mantêm suas próprias licenças e créditos. Veja [LICENSE](LICENSE), [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) e [CITATION.cff](CITATION.cff). A licença do código não é estendida aos datasets e publicações de terceiros.

## Guia didático

[Resumo didático - 6páginas](pdf/Resumo_Didatico_MininetFed2.pdf): explicação dos conceitos, do desenho, dos resultados, da contribuição e das extensões futuras. Para regenerar: `python -m pip install -r requirements-docs.txt` e `python docs/gerar_resumo_didatico.py` (fontesDejaVu emLinux). O guia é separado do artigo e não integra seu limite de páginas.
