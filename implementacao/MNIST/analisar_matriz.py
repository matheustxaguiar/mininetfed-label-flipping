"""Revalida matriz v1, exporta dados e estatísticas descritivas pareadas."""
import argparse
import contextlib
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import statistics as st
from collections import defaultdict

import numpy as np
import validar_p0
from run_attacks import matrix

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[1]


def write_csv(path, rows):
    with path.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)


def identity(r):
    return (r['seed'], r['aggregation'], r['attack'], tuple(r['attackers']), r['budget'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('batch', type=Path)
    p.add_argument('--output', type=Path, default=ROOT / 'resultados/matriz-v1')
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    batch_file = args.batch / 'batch.json' if args.batch.is_dir() else args.batch
    batch = json.loads(batch_file.read_text())
    if batch['mode'] != 'matrix' or len(batch['runs']) != 42:
        raise ValueError('Esperada matriz de 42 condições')
    if sorted(map(identity, batch['runs'])) != sorted(map(identity, matrix())):
        raise ValueError('Condições executadas não correspondem ao protocolo v1')
    validar_p0.BASE = args.output  # Nunca reescrever reports criados como root.
    shutil.copy2(batch_file, args.output / 'batch.json')
    rows, curves, classes, configs = [], [], [], []
    hashes = {}
    for entry in batch['runs']:
        folder = BASE / 'runs' / entry['run']
        if entry['status'] != 'completed':
            raise ValueError('Run não concluída')
        with contextlib.redirect_stdout(io.StringIO()):
            validar_p0.run(folder)
        config = json.loads((folder / 'config.json').read_text())
        if config['rounds'] != 25 or config['training']['seed'] != entry['seed'] or config['aggregation'] != entry['aggregation']:
            raise ValueError('Configuração difere do plano')
        if config['attack_plan']['global_changed_samples'] != entry['budget'] or config['attack_plan']['attackers'] != sorted(entry['attackers']):
            raise ValueError('Dose ou atacantes diferem do plano')
        configs.append(config)
        metrics = [json.loads(line) for line in (folder / 'server_output/round_metrics.jsonl').read_text().splitlines()]
        with (folder / 'server_output/learning_curve.csv').open() as f:
            learning = list(csv.DictReader(f))
        common = dict(run=entry['run'], seed=entry['seed'], aggregation=entry['aggregation'],
                      budget=entry['budget'], attackers=len(entry['attackers']))
        for m, curve in zip(metrics, learning):
            curves.append({**common, 'round': m['round'], 'accuracy': float(curve['accuracy']),
                'f1': float(curve['f1']), 'source_to_target_rate': m['source_to_target_rate']})
        final = metrics[-1]['metrics']
        report = json.loads((args.output / 'reports' / (entry['run'] + '.json')).read_text())
        row = {**common, 'accuracy': report['final_accuracy'], 'f1': report['final_macro_f1'],
               'source_to_target_rate': report['final_source_to_target_rate'],
               'mean_round_seconds': report['mean_round_seconds'],
               'total_before_cleanup_seconds': config['timing_seconds']['total_before_cleanup']}
        rows.append(row)
        cm = np.asarray(final['confusion_matrix'])
        tp = np.diag(cm).astype(float)
        precision = np.divide(tp, cm.sum(axis=0), out=np.zeros(10), where=cm.sum(axis=0)>0)
        recall = np.divide(tp, cm.sum(axis=1), out=np.zeros(10), where=cm.sum(axis=1)>0)
        per_f1 = np.divide(2*precision*recall, precision+recall,
                           out=np.zeros(10), where=(precision+recall)>0)
        if not (np.isclose(row['accuracy'], tp.sum()/cm.sum(), atol=1e-10, rtol=0)
                and np.isclose(row['f1'], per_f1.mean(), atol=1e-10, rtol=0)
                and np.isclose(row['source_to_target_rate'], cm[1,7]/cm[1].sum(), atol=1e-10, rtol=0)):
            raise ValueError('Métricas finais não correspondem à matriz de confusão')
        if cm[1].sum() != 1135:
            raise ValueError('Suporte da classe de origem inesperado')
        for k in range(10):
            tp = cm[k,k]; precision = tp / cm[:,k].sum() if cm[:,k].sum() else 0
            recall = tp / cm[k].sum() if cm[k].sum() else 0
            classes.append({**common, 'class': k, 'support': int(cm[k].sum()), 'recall': recall,
                'f1': 2*precision*recall/(precision+recall) if precision+recall else 0})
        # Evidência compacta; datasets e checkpoints originais permanecem em runs.
        target = args.output / 'evidencias' / entry['run']; target.mkdir(parents=True, exist_ok=True)
        for file in [folder/'config.json', folder/'server_output/round_metrics.jsonl',
                     folder/'server_output/aggregation_audit.jsonl', folder/'server_output/learning_curve.csv']:
            shutil.copy2(file, target/file.name)
        for file in (folder/'clients').glob('*/attack_audit.json'):
            dest=target/'clients'/file.parent.name;dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file,dest/file.name)
        for file in [folder/'server_output/last.model.npz', folder/'server_output/best.model.npz']:
            hashes[str(file.relative_to(BASE))]=hashlib.sha256(file.read_bytes()).hexdigest()
    if any(c['code_sha256'] != configs[0]['code_sha256'] or c['dataset_manifest'] != configs[0]['dataset_manifest'] for c in configs):
        raise ValueError('Código ou partição variou entre as condições')
    controls = {(r['seed'],r['aggregation']):r for r in rows if r['budget']==0}
    fedavg = {(r['seed'],r['budget'],r['attackers']):r for r in rows if r['aggregation']=='fedavg'}
    groups = defaultdict(list)
    for r in rows:
        clean = controls[r['seed'],r['aggregation']]
        for metric in ['accuracy','f1','source_to_target_rate']:
            r['delta_'+metric+'_clean'] = r[metric]-clean[metric]
        groups[r['aggregation'],r['budget'],r['attackers']].append(r)
    summaries=[]
    for (agg,budget,n), items in sorted(groups.items()):
        summary=dict(aggregation=agg,budget=budget,attackers=n,repetitions=len(items))
        for metric in ['accuracy','f1','source_to_target_rate','delta_accuracy_clean','delta_f1_clean',
                       'delta_source_to_target_rate_clean','mean_round_seconds','total_before_cleanup_seconds']:
            values=[r[metric] for r in items];summary[metric+'_mean']=st.mean(values);summary[metric+'_std']=st.stdev(values)
        summaries.append(summary)
    paired=[]
    for r in rows:
        if r['aggregation']=='median':
            other=fedavg[r['seed'],r['budget'],r['attackers']]
            paired.append({k:r[k] for k in ['seed','budget','attackers']} | {
                'median_minus_fedavg_'+m:r[m]-other[m] for m in ['accuracy','f1','source_to_target_rate']})
    write_csv(args.output/'por_execucao.csv',rows);write_csv(args.output/'resumo_condicoes.csv',summaries)
    write_csv(args.output/'curvas.csv',curves);write_csv(args.output/'por_classe.csv',classes)
    write_csv(args.output/'diferencas_pareadas.csv',paired)
    (args.output/'checkpoints_sha256.json').write_text(json.dumps(hashes,indent=2))
    (args.output/'validacao.json').write_text(json.dumps({'verified_runs':42,'rounds_per_run':25,
        'total_rounds':1050,'same_code_and_partitions':True,'test_samples':10000,
        'analysis':'Última rodada; estatísticas descritivas, desvio-padrão amostral; sem teste de significância.',
        'total_before_cleanup_seconds':sum(r['total_before_cleanup_seconds'] for r in rows)},ensure_ascii=False,indent=2))
    os.environ.setdefault('MPLCONFIGDIR','/tmp/matplotlib-matriz')
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':10})
    figures=ROOT/'artigo/figures';figures.mkdir(exist_ok=True)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),sharey=True)
    for ax,budget in zip(axes,[300,600]):
        for agg,color in [('fedavg','#2266aa'),('median','#bb5533')]:
            ss=[s for s in summaries if s['aggregation']==agg and s['budget']==budget]
            ax.errorbar([s['attackers'] for s in ss],[100*s['delta_accuracy_clean_mean'] for s in ss],
                yerr=[100*s['delta_accuracy_clean_std'] for s in ss],marker='o',capsize=4,label=agg,color=color)
        ax.axhline(0,color='gray',lw=.8);ax.set(title=f'Dose global: {budget}',xlabel='Clientes atacantes',xticks=[1,2,3]);ax.grid(alpha=.2)
    axes[0].set_ylabel('Diferença de acurácia vs. limpo (p.p.)');axes[1].legend();fig.tight_layout()
    fig.savefig(figures/'efeito-dose.pdf');fig.savefig(args.output/'efeito-dose.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),sharey=True)
    for ax,agg in zip(axes,['fedavg','median']):
        for budget,n,label in [(0,0,'Limpo'),(300,1,'300 / 1 atacante'),(300,3,'300 / 3 atacantes'),(600,1,'600 / 1 atacante'),(600,3,'600 / 3 atacantes')]:
            selected=[c for c in curves if c['aggregation']==agg and c['budget']==budget and c['attackers']==n]
            y=np.array([[c['f1'] for c in selected if c['seed']==seed] for seed in [42,43,44]])
            ax.plot(np.arange(1,26),y.mean(axis=0),label=label,lw=1.3)
        ax.set(title=agg,xlabel='Rodada');ax.grid(alpha=.2)
    axes[0].set_ylabel('F1 macro médio');axes[1].legend(fontsize=8);fig.tight_layout()
    fig.savefig(figures/'curvas-matriz.pdf');fig.savefig(args.output/'curvas-matriz.png',dpi=160);plt.close(fig)
    lines=['# Análise da matriz v1','', '42 execuções revalidadas, 25 rodadas cada (1.050 rodadas). Mesmos hashes de código e de partição; doses e participantes conferidos. Última rodada usada em todos os resultados.','',
       '| Agregador | Dose | Atacantes | Acurácia média ± DP (%) | F1 macro médio | 1→7 média (%) | Δ acurácia vs. limpo (p.p.) |',
       '|---|---:|---:|---:|---:|---:|---:|']
    for s in summaries:
        lines.append(f"| {s['aggregation']} | {s['budget']} | {s['attackers']} | {100*s['accuracy_mean']:.4f} ± {100*s['accuracy_std']:.4f} | {s['f1_mean']:.6f} | {100*s['source_to_target_rate_mean']:.4f} | {100*s['delta_accuracy_clean_mean']:+.4f} |")
    lines += ['', 'A taxa 1→7 permaneceu baixa (1 ou 2 exemplos entre 1.135 exemplos da classe de origem). Não há degradação grande nem vantagem consistente da mediana neste regime. Isso não demonstra equivalência dos agregadores, ausência geral de risco ou robustez contra doses maiores, outras distribuições ou adversários adaptativos.', '',
       'A corrupção global é de 0,5%/1% do treino. As repetições combinam sementes de treinamento e rotação previamente fixada da identidade adversária. Só há três repetições e uma partição IID; não se deve atribuir significância estatística a diferenças tão pequenas.', '',
       'O achado principal é negativo sob o protocolo definido: a redistribuição do orçamento não produziu perda expressiva nas métricas observadas. Preservar esta matriz; qualquer nova dose/configuração é uma extensão exploratória separada, definida antes de sua execução.']
    (args.output/'ANALISE.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps({'verified_runs':42,'output':str(args.output),'total_minutes_before_cleanup':sum(r['total_before_cleanup_seconds'] for r in rows)/60},indent=2))

if __name__=='__main__':main()
