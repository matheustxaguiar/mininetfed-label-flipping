"""Recalcula estatísticas e figuras a partir das evidências publicadas, sem rede/root."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics
import os
import numpy as np

ROOT=Path(__file__).resolve().parents[1]

def save_csv(path, rows):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,default=ROOT/'resultados/matriz-v1')
    parser.add_argument('--output',type=Path,default=ROOT/'resultados/reproduzidos')
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    batch=json.loads((args.input/'batch.json').read_text())
    if len(batch['runs'])!=42 or any(r['status']!='completed' for r in batch['runs']):
        raise ValueError('Esperadas 42 execuções concluídas')
    rows, curves=[],[]
    for entry in batch['runs']:
        folder=args.input/'evidencias'/entry['run']
        cfg=json.loads((folder/'config.json').read_text())
        metrics=[json.loads(l) for l in (folder/'round_metrics.jsonl').read_text().splitlines()]
        agg=[json.loads(l) for l in (folder/'aggregation_audit.jsonl').read_text().splitlines()]
        if [m['round'] for m in metrics]!=list(range(25)) or [a['round'] for a in agg]!=list(range(25)):
            raise ValueError('Rodadas ausentes')
        audits=[json.loads(p.read_text()) for p in (folder/'clients').glob('*/attack_audit.json')]
        if len(audits)!=8 or sum(a['changed_samples'] for a in audits)!=entry['budget']:
            raise ValueError('Auditorias de dose inconsistentes')
        if any(a['aggregation']!=entry['aggregation'] or len(set(a['clients']))!=8 for a in agg):
            raise ValueError('Agregação ou participantes divergentes')
        common={k:entry[k] for k in ['seed','aggregation','budget']};common['attackers']=len(entry['attackers'])
        for m in metrics:
            cm=np.asarray(m['metrics']['confusion_matrix'],dtype=float)
            if cm.shape!=(10,10) or cm.sum()!=10000 or cm[1].sum()!=1135 or (cm<0).any():
                raise ValueError('Matriz de confusão inconsistente')
            tp=np.diag(cm);p=np.divide(tp,cm.sum(axis=0),out=np.zeros(10),where=cm.sum(axis=0)>0)
            recall=np.divide(tp,cm.sum(axis=1),out=np.zeros(10),where=cm.sum(axis=1)>0)
            f1=np.divide(2*p*recall,p+recall,out=np.zeros(10),where=(p+recall)>0).mean()
            acc=tp.sum()/cm.sum();rate=cm[1,7]/cm[1].sum()
            if not np.isclose(acc,m['metrics']['accuracy'],rtol=0,atol=1e-10) or not np.isclose(f1,m['metrics']['f1'],rtol=0,atol=1e-10):
                raise ValueError('Métricas derivadas divergem das matrizes')
            curves.append({**common,'round':m['round'],'accuracy':acc,'f1':f1,'source_to_target_rate':rate})
        rows.append({**common,'run':entry['run'],'accuracy':acc,'f1':f1,'source_to_target_rate':rate})
    controls={(r['seed'],r['aggregation']):r for r in rows if r['budget']==0}
    groups=defaultdict(list)
    for r in rows:
        clean=controls[r['seed'],r['aggregation']]
        r['delta_accuracy_clean']=r['accuracy']-clean['accuracy']
        groups[r['aggregation'],r['budget'],r['attackers']].append(r)
    summaries=[]
    for (agg,budget,n),items in sorted(groups.items()):
        if len(items)!=3:raise ValueError('Esperadas três repetições por condição')
        s=dict(aggregation=agg,budget=budget,attackers=n)
        for key in ['accuracy','f1','source_to_target_rate','delta_accuracy_clean']:
            values=[r[key] for r in items];s[key+'_mean']=statistics.mean(values);s[key+'_std']=statistics.stdev(values)
        summaries.append(s)
    with (args.input/'resumo_condicoes.csv').open() as f:published=list(csv.DictReader(f))
    for s in summaries:
        original=next(p for p in published if p['aggregation']==s['aggregation'] and int(p['budget'])==s['budget'] and int(p['attackers'])==s['attackers'])
        for k,v in s.items():
            if k.endswith(('_mean','_std')) and not np.isclose(v,float(original[k]),rtol=0,atol=1e-10):
                raise ValueError(f'Resumo publicado diverge: {k}')
    save_csv(args.output/'resumo_recalculado.csv',summaries)
    save_csv(args.output/'por_execucao_recalculado.csv',rows)
    os.environ.setdefault('MPLCONFIGDIR','/tmp/matplotlib-mininetfed')
    import matplotlib;matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),sharey=True)
    for ax,budget in zip(axes,[300,600]):
        for agg in ['fedavg','median']:
            ss=[s for s in summaries if s['aggregation']==agg and s['budget']==budget]
            ax.errorbar([s['attackers'] for s in ss],[100*s['delta_accuracy_clean_mean'] for s in ss],yerr=[100*s['delta_accuracy_clean_std'] for s in ss],marker='o',capsize=4,label=agg)
        ax.axhline(0,color='gray',lw=.8);ax.set(title=f'Dose global: {budget}',xlabel='Atacantes',xticks=[1,2,3]);ax.grid(alpha=.2)
    axes[0].set_ylabel('Diferença de acurácia vs. limpo (p.p.)');axes[1].legend();fig.tight_layout();fig.savefig(args.output/'efeito-dose.png',dpi=160);plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(9,3.5),sharey=True)
    for ax,agg in zip(axes,['fedavg','median']):
        for budget,n,label in [(0,0,'Limpo'),(300,1,'300 / 1 atacante'),(300,3,'300 / 3 atacantes'),(600,1,'600 / 1 atacante'),(600,3,'600 / 3 atacantes')]:
            selected=[c for c in curves if c['aggregation']==agg and c['budget']==budget and c['attackers']==n]
            y=np.array([[c['f1'] for c in selected if c['seed']==seed] for seed in [42,43,44]])
            ax.plot(range(1,26),y.mean(axis=0),label=label)
        ax.set(title=agg,xlabel='Rodada');ax.grid(alpha=.2)
    axes[0].set_ylabel('F1 macro médio');axes[1].legend(fontsize=7);fig.tight_layout();fig.savefig(args.output/'curvas-matriz.png',dpi=160);plt.close(fig)
    print(f'OK: 42 execuções / 1.050 matrizes conferidas; estatísticas publicadas reproduzidas. Saídas: {args.output}')

if __name__=='__main__':main()
