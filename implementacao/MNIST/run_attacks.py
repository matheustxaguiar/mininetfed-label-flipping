"""Matriz v1 e smoke de ataques. Cada execução de rede ocorre em subprocesso root."""
import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import subprocess
import sys
from attack_plan import build_attack_plan
from experiment import validate_data

BASE = Path(__file__).resolve().parent


def matrix():
    cases = []
    for seed in [42, 43, 44]:
        # Rotação definida antes dos resultados, mesma em ambos os agregadores.
        offset = 3 * (seed - 42)
        for agg in ['fedavg', 'median']:
            cases.append(dict(seed=seed, aggregation=agg, attack='none', attackers=[], budget=0))
            for budget in [300, 600]:
                for count in [1, 2, 3]:
                    ids = [f'client{(offset + i) % 8}' for i in range(count)]
                    cases.append(dict(seed=seed, aggregation=agg, attack='targeted', attackers=ids, budget=budget))
    random.Random(20261129).shuffle(cases)
    return cases


def cases_for(mode):
    if mode == 'matrix':
        return matrix()
    if mode == 'pilot8':
        return [dict(seed=42, aggregation=agg, attack=attack,
                     attackers=[] if attack == 'none' else ['client0', 'client1', 'client2'],
                     budget=0 if attack == 'none' else 600)
                for agg in ['fedavg', 'median'] for attack in ['none', 'targeted']]
    return [dict(seed=42, aggregation=agg, attack=attack,
                 attackers=[] if attack == 'none' else ['client0'], budget=0 if attack == 'none' else 10)
            for agg in ['fedavg', 'median'] for attack in ['none', 'collapse', 'targeted', 'random-wrong']]


def write_matrix(destination):
    with destination.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=['order', 'seed', 'aggregation', 'attack',
            'attackers', 'budget', 'rounds', 'attack_seed', 'status'])
        writer.writeheader()
        for i, case in enumerate(matrix()):
            writer.writerow({**case, 'order': i, 'attackers': ' '.join(case['attackers']),
                             'rounds': 25, 'attack_seed': 2026, 'status': 'planned'})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['smoke', 'pilot8', 'matrix'])
    parser.add_argument('--data-dir', required=True, type=Path)
    parser.add_argument('--preflight-only', action='store_true')
    args = parser.parse_args()
    manifest = validate_data(args.data_dir)
    expected = 4 if args.mode == 'smoke' else 8
    if manifest['n_clients'] != expected:
        parser.error(f'{args.mode} exige {expected} clientes')
    cases = cases_for(args.mode)
    for case in cases:
        build_attack_plan(args.data_dir, manifest, case['attack'], case['attackers'], case['budget'], 2026)
    print(f'Pré-validação OK: {len(cases)} condições; {expected} clientes; dose viável em todas.', flush=True)
    if args.preflight_only:
        return
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    batch_dir = BASE / 'reports' / f'batch-{args.mode}-{stamp}'
    batch_dir.mkdir(parents=True, exist_ok=False)
    index = {'mode': args.mode, 'order_seed': 20261129, 'attack_seed': 2026,
             'data_dir': str(args.data_dir.resolve()), 'runs': []}
    for i, case in enumerate(cases):
        name = f'{args.mode}-{stamp}-{i:02d}'
        command = [sys.executable, str(BASE / 'experiment.py'), '--data-dir', str(args.data_dir.resolve()),
                   '--run-name', name, '--rounds', str(25 if args.mode == 'matrix' else 2),
                   '--seed', str(case['seed']), '--aggregation', case['aggregation'],
                   '--attack', case['attack'], '--poison-budget', str(case['budget']),
                   '--attack-seed', '2026', '--attackers', *case['attackers']]
        entry = {**case, 'run': name, 'status': 'running'}
        index['runs'].append(entry)
        def save():
            (batch_dir / 'batch.json').write_text(json.dumps(index, indent=2) + '\n')
        save()
        print(f'[{i+1}/{len(cases)}] {case}', flush=True)
        try:
            # Evita espera indefinida se o loop MQTT de algum nó falhar.
            process = subprocess.Popen(command)
            try:
                code = process.wait(timeout=1200)
            except subprocess.TimeoutExpired:
                process.terminate()  # experiment.py executa finally/net.stop().
                try:
                    process.wait(timeout=45)
                except subprocess.TimeoutExpired:
                    process.kill(); process.wait()
                raise
            if code:
                raise subprocess.CalledProcessError(code, command)
            subprocess.run([sys.executable, str(BASE / 'validar_p0.py'), 'run', str(BASE / 'runs' / name)],
                           check=True)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            entry.update(status='failed', error=str(exc)); save()
            raise SystemExit(f'Bateria interrompida. Preserve {batch_dir}; não apague a execução com falha.') from exc
        entry['status'] = 'completed'; save()
    print(f'Bateria concluída e validada: {batch_dir}', flush=True)


if __name__ == '__main__':
    main()
