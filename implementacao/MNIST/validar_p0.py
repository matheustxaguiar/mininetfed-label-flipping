"""Confere partições ou resultados de uma execução P0, sem precisar de root."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
from experiment import validate_data

BASE = Path(__file__).resolve().parent

def partitions(folder, train_total, test_total):
    manifest = validate_data(folder)
    for split, total in [('train', train_total), ('test', test_total)]:
        indices = []
        for client in manifest['clients']:
            with np.load(folder / client['id'] / 'data.npz', allow_pickle=False) as data:
                ids = data[split + '_indices']
                if len(ids) != len(data['y_' + split]):
                    raise ValueError('Contagens inconsistentes')
                indices.extend(ids.tolist())
        if len(indices) != total or len(set(indices)) != total:
            raise ValueError(f'Partição {split} incompleta ou sobreposta')
    print(f'PARTIÇÕES OK: {folder}: treino={train_total}, teste={test_total}; hashes válidos; índices disjuntos dentro de cada split.')

def run(folder):
    config = json.loads((folder / 'config.json').read_text())
    if config['status'] != 'completed':
        raise ValueError('Execução não concluída')
    with (folder / 'server_output/learning_curve.csv').open() as f:
        rows = list(csv.DictReader(f))
    if [int(row['round']) for row in rows] != list(range(config['rounds'])):
        raise ValueError('Rodadas ausentes, repetidas ou fora de ordem')
    for row in rows:
        for name in ['accuracy', 'precision', 'recall', 'f1']:
            value = float(row[name])
            if not np.isfinite(value) or not 0 <= value <= 1:
                raise ValueError(f'Métrica inválida: {name}')
        expected_clients = config['dataset_manifest']['n_clients']
        if int(row['n_selected_clients']) != expected_clients or int(row['n_metric_responses']) != expected_clients:
            raise ValueError('Número de respostas difere do manifesto')
    expected_shapes = [(784,128), (128,), (128,10), (10,)]
    for checkpoint in ['last.model.npz','best.model.npz']:
        with np.load(folder/'server_output'/checkpoint, allow_pickle=False) as data:
            for i, shape in enumerate(expected_shapes):
                weights = data[f'p{i}']
                if weights.shape != shape or not np.all(np.isfinite(weights)):
                    raise ValueError('Checkpoint inválido')
    extra = {}
    if 'attack_plan' in config:
        from prepare_data import sha256
        import hashlib
        audits = []
        for client in config['dataset_manifest']['clients']:
            cid = client['id']
            client_folder = folder / 'clients' / cid
            if sha256(client_folder / 'data.npz') != client['data_sha256']:
                raise ValueError('Arquivo de dados foi modificado')
            actual = json.loads((client_folder / 'attack_audit.json').read_text())
            expected = config['attack_plan']['clients'][cid]
            if any(actual[key] != value for key, value in expected.items()):
                raise ValueError(f'Auditoria do ataque diverge do plano: {cid}')
            with np.load(client_folder / 'data.npz', allow_pickle=False) as data:
                digest = hashlib.sha256(data['y_test'].astype(np.int64).tobytes()).hexdigest()
            if actual['clean_test_labels_sha256'] != digest:
                raise ValueError('Rótulos de teste divergentes')
            audits.append(actual)
        server = folder / 'server_output'
        records = [json.loads(line) for line in (server / 'round_metrics.jsonl').read_text().splitlines()]
        aggregation = [json.loads(line) for line in (server / 'aggregation_audit.jsonl').read_text().splitlines()]
        for sequence in (records, aggregation):
            if [r['round'] for r in sequence] != list(range(config['rounds'])):
                raise ValueError('Auditoria de rodadas incompleta')
        support = sum(c['test_samples'] for c in config['dataset_manifest']['clients'])
        for record, agg in zip(records, aggregation):
            cm = np.asarray(record['metrics']['confusion_matrix'])
            if cm.shape != (10, 10) or (cm < 0).any() or cm.sum() != support:
                raise ValueError('Matriz global de confusão inválida')
            if agg['aggregation'] != config['aggregation'] or sorted(agg['clients']) != sorted(config['client_settings']):
                raise ValueError('Agregador ou participantes divergentes')
        extra = {'aggregation': config['aggregation'],
                 'global_changed_samples': sum(a['changed_samples'] for a in audits),
                 'final_source_to_target_rate': records[-1]['source_to_target_rate']}
    result = {**extra, 'run': folder.name, 'rounds': len(rows), 'final_accuracy': float(rows[-1]['accuracy']),
              'final_macro_f1': float(rows[-1]['f1']), 'first_accuracy': float(rows[0]['accuracy']),
              'first_macro_f1': float(rows[0]['f1']),
              'mean_round_seconds': float(np.mean([float(row['round_duration_sec']) for row in rows])),
              'timing_seconds': config.get('timing_seconds', {}),
              'interpretation': 'Métricas da última rodada. Variação positiva não é garantida em duas rodadas; verificar piloto.'}
    print(json.dumps(result, indent=2))
    reports=BASE/'reports';reports.mkdir(exist_ok=True)
    (reports/(folder.name+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print('RESULTADOS E CHECKPOINTS OK')

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    data=sub.add_parser('partitions');data.add_argument('folder',type=Path);data.add_argument('--train',type=int,required=True);data.add_argument('--test',type=int,required=True)
    results=sub.add_parser('run');results.add_argument('folder',type=Path)
    args=parser.parse_args()
    if args.command=='partitions':partitions(args.folder,args.train,args.test)
    else:run(args.folder)
