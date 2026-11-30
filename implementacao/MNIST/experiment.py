"""MNIST na MininetFed 2.0: ataques de rótulos, All, FedAvg ou mediana."""
import argparse
import csv
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time
import platform
import signal

from prepare_data import sha256
from attack_plan import build_attack_plan

BASE = Path(__file__).resolve().parent


def validate_data(folder):
    manifest = json.loads((folder / 'manifest.json').read_text())
    clients = manifest['clients']
    if not manifest.get('official_source'):
        raise ValueError('O experimento exige partições do MNIST oficial')
    if len(clients) != manifest['n_clients'] or not clients:
        raise ValueError('Manifesto inconsistente')
    for i, client in enumerate(clients):
        if client['id'] != f'client{i}' or client['train_samples'] < 1 or client['test_samples'] < 1:
            raise ValueError('Cliente inválido no manifesto')
        if sha256(folder / client['id'] / 'data.npz') != client['data_sha256']:
            raise ValueError(f"Dados alterados para {client['id']}; prepare outra partição")
    return manifest


def main():
    def interrupted(signum, frame):
        raise KeyboardInterrupt(f'Sinal {signum}: limpeza da rede solicitada')
    signal.signal(signal.SIGTERM, interrupted)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data-dir', type=Path, default=BASE / 'prepared/seed42-n4-exact')
    parser.add_argument('--run-name', default=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ'))
    parser.add_argument('--rounds', type=int, default=10)
    parser.add_argument('--epochs', type=int, default=1)
    parser.add_argument('--batch-size', type=int, default=128)
    parser.add_argument('--learning-rate', type=float, default=0.05)
    parser.add_argument('--seed', type=int, default=42, help='Inicialização do modelo e embaralhamento local')
    parser.add_argument('--aggregation', choices=['fedavg', 'median'], default='fedavg')
    parser.add_argument('--attack', choices=['none', 'collapse', 'targeted', 'random-wrong'], default='none')
    parser.add_argument('--attackers', nargs='*', default=[], help='IDs: client0 client1 ...')
    parser.add_argument('--poison-budget', type=int, help='Total GLOBAL exato; omitido = todos os elegíveis')
    parser.add_argument('--attack-seed', type=int, default=2026, help='Independente da semente de treinamento')
    parser.add_argument('--source-class', type=int, default=1)
    parser.add_argument('--target-class', type=int, default=7)
    parser.add_argument('--dry-run', action='store_true', help='Valida dados/dose sem Docker ou root')
    args = parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', args.run_name):
        parser.error('run-name deve conter somente letras, números, hífen e sublinhado')
    if args.rounds < 1 or args.epochs < 1 or args.batch_size < 1 or not 0 < args.learning_rate < float('inf') or args.seed < 0:
        parser.error('Rodadas, épocas, batch-size e taxa devem ser positivos; seed não negativo')
    try:
        manifest = validate_data(args.data_dir.resolve())
        client_attacks, attack_audit = build_attack_plan(args.data_dir.resolve(), manifest,
            args.attack, args.attackers, args.poison_budget, args.attack_seed,
            args.source_class, args.target_class)
    except (OSError, ValueError, KeyError) as exc:
        parser.error(f'Partições inválidas: {exc}. Execute prepare_data.py primeiro.')
    if args.dry_run:
        print(json.dumps({'aggregation': args.aggregation, 'attack_plan': attack_audit}, indent=2))
        return
    if os.geteuid() != 0:
        parser.error('Execute por bash executar-mnist.sh para obter privilégios de rede')
    if not os.environ.get('DISPLAY'):
        parser.error('Este exemplo usa xterm; execute em uma sessão gráfica com DISPLAY')

    # Imports da rede ficam aqui: preparação e --help funcionam sem Docker/root.
    from mininetfed.core.dto.metrics import MetricType
    from mininetfed.core.fed_options import ServerOptions, ClientAcceptorType, ClientSelectorType, AggregatorType
    from mininetfed.sim.net import MininetFed
    from mininetfed.sim.nodes import FedServerNode, FedClientNode, FedBrokerNode
    from mininetfed.sim.util.docker_utils import build_fed_node_docker_image

    run_dir = BASE / 'runs' / args.run_name
    run_dir.mkdir(parents=True, exist_ok=False)
    settings = {'seed': args.seed, 'epochs': args.epochs,
                'batch_size': args.batch_size, 'learning_rate': args.learning_rate}
    config = {'status': 'preparing', 'dataset_manifest': manifest, 'training': settings,
              'rounds': args.rounds, 'selection': 'all', 'aggregation': args.aggregation,
              'client_settings': client_attacks, 'attack_plan': attack_audit,
              'model': 'MLP 784-128(ReLU)-10, SGD, cross-entropy, NumPy, CPU',
              'network': 'one standalone OVS switch; no configured link impairment',
              'host_python': sys.version, 'host_platform': platform.platform(),
              'timing_seconds': {}, 'code_sha256': {}}
    for source in sorted((BASE / 'client_code').glob('*.py')) + sorted((BASE / 'server').glob('*.py')) + [BASE / 'experiment.py', BASE / 'prepare_data.py', BASE / 'attack_plan.py']:
        config['code_sha256'][str(source.relative_to(BASE))] = sha256(source)
    config_file = run_dir / 'config.json'

    def save_status(status, error=None):
        config['status'] = status
        if error is not None:
            config['error'] = str(error)
        config_file.write_text(json.dumps(config, indent=2) + '\n')

    start_total = time.perf_counter()
    save_status('preparing')
    net = None
    original_cwd = Path.cwd()
    try:
        for client in manifest['clients']:
            target = run_dir / 'clients' / client['id']
            shutil.copytree(args.data_dir.resolve() / client['id'], target)
            for source in (BASE / 'client_code').glob('*.py'):
                shutil.copy2(source, target)
        server_dir = run_dir / 'server_output'
        shutil.copytree(BASE / 'server', server_dir)
        start_image = time.perf_counter()
        image = build_fed_node_docker_image('mnist_numpy', str(BASE / 'client_code/client_requirements.txt'))['tag']
        config['timing_seconds']['image_build_or_cache'] = time.perf_counter() - start_image
        start_network = time.perf_counter()
        server_args = {ServerOptions.MIN_CLIENTS: manifest['n_clients'], ServerOptions.NUM_ROUNDS: args.rounds,
                       ServerOptions.STOP_VALUE: 1.0, ServerOptions.TARGET_METRIC: MetricType.F1,
                       ServerOptions.CLIENT_ACCEPTOR: ClientAcceptorType.ALL_CLIENTS,
                       ServerOptions.CLIENT_SELECTOR: ClientSelectorType.ALL_CLIENTS,
                       ServerOptions.MODEL_AGGREGATOR: AggregatorType.FED_AVG}
        # O override do servidor seleciona a regra; não modifica o pacote instalado.
        server_args.update({'aggregation_rule': args.aggregation,
                            'source_class': args.source_class, 'target_class': args.target_class})
        os.chdir(run_dir)
        net = MininetFed(controller=None)
        switch = net.addSwitch('s1', failMode='standalone')
        broker = net.addHost('broker', cls=FedBrokerNode)
        net.addLink(switch, broker)
        server = net.addHost('server', cls=FedServerNode, script='mnist_server.py',
                             server_folder=str(server_dir), server_args=server_args)
        net.addLink(switch, server)
        for client in manifest['clients']:
            host = net.addHost(client['id'], cls=FedClientNode, script='mnist_client.py',
                               client_folder=str(run_dir / 'clients' / client['id']), dimage=image,
                               client_args={**settings, **client_attacks[client['id']]},
                               environment={'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1'})
            net.addLink(switch, host)
        net.build()
        switch.start([])
        config['timing_seconds']['network_setup'] = time.perf_counter() - start_network
        save_status('running')
        start_federation = time.perf_counter()
        net.runFed()
        config['timing_seconds']['federation_including_node_startup'] = time.perf_counter() - start_federation
        with (server_dir / 'learning_curve.csv').open() as stream:
            rows = list(csv.DictReader(stream))
        if len(rows) != args.rounds or not (server_dir / 'best.model.npz').exists():
            raise RuntimeError('Resultados incompletos')
        config['timing_seconds']['total_before_cleanup'] = time.perf_counter() - start_total
        save_status('completed')
        print(f'Experimento concluído: {run_dir}', flush=True)
    except BaseException as exc:
        config['timing_seconds']['total_before_cleanup'] = time.perf_counter() - start_total
        save_status('failed', exc)
        raise
    finally:
        if net is not None:
            net.stop()
        os.chdir(original_cwd)


if __name__ == '__main__':
    main()
