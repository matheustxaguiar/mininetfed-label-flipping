"""Testes de dose, integridade e integração com os objetos reais da MininetFed."""
import sys
from pathlib import Path
import json
from unittest.mock import patch
import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
for path in [BASE, BASE / 'client_code', BASE / 'server']:
    sys.path.insert(0, str(path))
from attacks import poison_labels
from aggregation import coordinate_median
from attack_plan import build_attack_plan
from mnist_client import MNISTClient
from mnist_server import MNISTServer
from prepare_data import prepare, sha256
from mininetfed.core.dto.client_state import ClientState
from mininetfed.core.dto.training_data import TrainingData
from mininetfed.core.nodes.fed_node import FedNode
from mininetfed.core.fed_options import AggregatorType
from mininetfed.core.dto.dataset_info import DatasetInfo


@pytest.mark.parametrize('attack', ['none', 'collapse', 'targeted', 'random-wrong'])
def test_attack_rules_and_input_immutable(attack):
    labels = np.tile(np.arange(10), 30)
    original = labels.copy()
    count = 0 if attack == 'none' else 17
    changed, audit = poison_labels(labels, attack, count, 42)
    np.testing.assert_array_equal(labels, original)
    ids = np.flatnonzero(changed != labels)
    assert len(ids) == count == audit['changed_samples']
    if attack == 'targeted':
        assert (labels[ids] == 1).all() and (changed[ids] == 7).all()
    if attack == 'collapse':
        np.testing.assert_array_equal(changed[ids], np.where(labels[ids] == 0, 1, 0))
    if attack == 'random-wrong':
        assert (changed[ids] != labels[ids]).all()
    again, same = poison_labels(labels, attack, count, 42)
    np.testing.assert_array_equal(changed, again)
    assert audit == same


def test_simultaneous_collapse_and_invalid_budget():
    result, _ = poison_labels(np.arange(10), 'collapse')
    np.testing.assert_array_equal(result, [1, 0, 0, 0, 0, 0, 0, 0, 0, 0])
    with pytest.raises(ValueError, match='excede'):
        poison_labels(np.arange(10), 'targeted', 2)


def test_targeted_doses_are_nested():
    labels = np.tile(np.arange(10), 50)
    _, small = poison_labels(labels, 'targeted', 10, 2026)
    _, large = poison_labels(labels, 'targeted', 20, 2026)
    assert set(small['changed_local_indices']) <= set(large['changed_local_indices'])


@pytest.mark.parametrize('values,expected', [([1, 2, 999], 2), ([1, 2, 4, 999], 3)])
def test_coordinate_median_known_outlier_and_even_case(values, expected):
    models = [[np.array([v, -v], dtype=np.float32)] for v in values]
    before = [[a.copy() for a in m] for m in models]
    np.testing.assert_array_equal(coordinate_median(models)[0], [expected, -expected])
    for a, b in zip(models, before):
        np.testing.assert_array_equal(a[0], b[0])
    with pytest.raises(ValueError):
        coordinate_median([[np.array([np.nan])]])
    with pytest.raises(ValueError):
        coordinate_median([[np.ones(2)], [np.ones(3)]])


def synthetic_data(tmp_path, n_clients=4):
    labels = np.tile(np.arange(10, dtype=np.uint8), 40)
    images = np.zeros((len(labels), 28, 28), dtype=np.uint8)
    images.reshape(len(labels), -1)[np.arange(len(labels)), labels] = 255
    source = tmp_path / 'synthetic.npz'
    np.savez(source, x_train=images, y_train=labels, x_test=images[:80], y_test=labels[:80])
    folder = tmp_path / 'partitions'
    prepare(source, folder, n_clients=n_clients, seed=42)
    return folder, json.loads((folder / 'manifest.json').read_text())


def test_global_budget_is_identical_for_different_attacker_counts(tmp_path):
    folder, manifest = synthetic_data(tmp_path, 8)
    for n in [1, 2, 3]:
        _, audit = build_attack_plan(folder, manifest, 'targeted', [f'client{i}' for i in range(n)], 5, 42)
        assert audit['global_changed_samples'] == 5
        assert sum(a['changed_samples'] for a in audit['clients'].values()) == 5
    with pytest.raises(ValueError):
        build_attack_plan(folder, manifest, 'targeted', ['client0'], 999, 42)
    with pytest.raises(ValueError):
        build_attack_plan(folder, manifest, 'targeted', ['client0', 'client0'], 5, 42)


def test_server_dispatch_uses_actual_median_not_fedavg():
    server = MNISTServer()
    server.model_aggregator = AggregatorType.FED_AVG
    states, responses = {}, []
    for i, value in enumerate([1, 2, 999]):
        cid = f'client{i}'
        states[cid] = ClientState(cid)
        states[cid].set_dataset_info(DatasetInfo(cid, 100))
        responses.append(TrainingData(cid, True, 0, [np.array([value], dtype=np.float32)]))
    server.aggregation_rule = 'median'
    assert server.aggregate_model(responses, states)[0][0] == 2
    server.aggregation_rule = 'fedavg'
    np.testing.assert_allclose(server.aggregate_model(responses, states)[0], [334], atol=0.0001)


@pytest.mark.parametrize('aggregation', ['fedavg', 'median'])
@pytest.mark.parametrize('attack', ['collapse', 'targeted', 'random-wrong'])
def test_two_round_client_server_path_without_network(tmp_path, aggregation, attack):
    # Comunicação excluída: este teste não é evidência de emulação de rede.
    folder, manifest = synthetic_data(tmp_path)
    plan, audit = build_attack_plan(folder, manifest, attack, ['client0'], 5, 2026)
    clients, states = [], {}
    hashes = {c['id']: sha256(folder / c['id'] / 'data.npz') for c in manifest['clients']}
    with patch.object(FedNode, 'configure'):
        for cid, settings in plan.items():
            c = MNISTClient()
            c.configure(cid, 'unused', str(folder / cid), {**settings, 'seed': 42})
            clients.append(c)
            state = ClientState(cid); state.set_dataset_info(c.dataset_info); states[cid] = state
        honest = MNISTClient()
        honest.configure('client0', 'unused', str(folder / 'client0'), {'seed': 42, 'attack': 'none'})
        assert clients[0].rng.bit_generator.state == honest.rng.bit_generator.state
        # Restaura auditoria do atacante após o controle usado neste teste.
        clients[0].prepare_data(folder / 'client0')
    server = MNISTServer()
    server.aggregation_rule = aggregation
    server.output_folder = tmp_path
    server.server_args = {'source_class': 1, 'target_class': 7}
    for round_id in range(2):
        server.current_round = round_id
        responses = []
        for c in clients:
            c.current_round = round_id
            assert c.fit()
            responses.append(TrainingData(c.client_id, True, round_id, c.get_weights()))
        # Ordem de chegada inversa deve resultar na mesma ordem canônica.
        weights = server.aggregate_model(list(reversed(responses)), states)
        metrics = []
        for c in clients:
            c.update_weights(weights); metrics.append(c.evaluate())
        result = server.aggregate_metrics(metrics, [100] * 4)
        assert np.asarray(result.get_metric('confusion_matrix')).sum() == 80
    records = [json.loads(line) for line in (tmp_path / 'round_metrics.jsonl').read_text().splitlines()]
    assert len(records) == 2 and records[-1]['source_to_target_rate'] is not None
    for c in clients:
        assert sha256(folder / c.client_id / 'data.npz') == hashes[c.client_id]
        actual = json.loads((folder / c.client_id / 'attack_audit.json').read_text())
        assert actual['changed_samples'] == (5 if c.client_id == 'client0' else 0)
        # A escolha de ataque não consome o gerador usado na ordem dos lotes.
        with np.load(folder / c.client_id / 'data.npz') as data:
            np.testing.assert_array_equal(c.y_test, data['y_test'])
    assert audit['global_changed_samples'] == 5
