"""Mostra resultados de uma execução; opcionalmente exporta uma curva PNG."""
import argparse
import csv
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_name')
    parser.add_argument('--plot', type=Path, help='Caminho do PNG, por exemplo resultados-mnist.png')
    args = parser.parse_args()
    folder = (BASE / 'runs' / args.run_name).resolve()
    if folder.parent != (BASE / 'runs').resolve():
        parser.error('Informe apenas o nome da execução')
    try:
        config = json.loads((folder / 'config.json').read_text())
    except OSError as exc:
        parser.error(f'Execução não encontrada: {exc}')
    print('Status:', config['status'])
    if config['status'] != 'completed':
        parser.exit(1, f"Execução incompleta. Consulte {folder} e os arquivos err.txt.\n")
    server = folder / 'server_output'
    print((server / 'metrics_summary.txt').read_text())
    with (server / 'learning_curve.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    print('Rodada | Accuracy | F1 macro | Duração (s)')
    for row in rows:
        print(f"{int(row['round']):6d} | {float(row['accuracy']):8.4f} | "
              f"{float(row['f1']):8.4f} | {float(row['round_duration_sec']):.2f}")
    if args.plot:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8, 4), layout='constrained')
        for metric in ('accuracy', 'f1', 'precision', 'recall'):
            ax.plot([int(row['round']) for row in rows], [float(row[metric]) for row in rows], label=metric)
        ax.set(xlabel='Rodada (inicia em 0)', ylabel='Métrica', ylim=(0, 1.02), title='MNIST — clientes honestos, All/FedAvg')
        ax.grid(alpha=.25)
        ax.legend()
        fig.savefig(args.plot, dpi=160)
        plt.close(fig)
        print('Gráfico:', args.plot.resolve())


if __name__ == '__main__':
    main()
