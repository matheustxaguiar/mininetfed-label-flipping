"""Valida partições e treinamento sem rede, Docker ou download de dados."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
for folder in [BASE, BASE / 'client_code', BASE / 'server']:
    sys.path.insert(0, str(folder))
from prepare_data import prepare, stratified_partition
from experiment import validate_data
from model import MLP
from mnist_client import MNISTClient
from mnist_server import MNISTServer
from mininetfed.core.nodes.fed_node import FedNode
from mininetfed.core.dto.client_state import ClientState
from mininetfed.core.dto.dataset_info import DatasetInfo
from mininetfed.core.dto.metrics import Metrics
from mininetfed.core.dto.training_data import TrainingData
from mininetfed.core.model_aggregators.fedavg import FedAvg


@pytest.fixture
def partitions(tmp_path):
    # Imagens artificiais somente para testes. Nunca são chamadas de MNIST real.
    labels = np.tile(np.arange(10, dtype=np.uint8), 10)
    images = np.zeros((len(labels), 28, 28), dtype=np.uint8)
    images.reshape(len(labels), -1)[np.arange(len(labels)), labels] = 255
    source = tmp_path / 'synthetic.npz'
    np.savez(source, x_train=images, y_train=labels, x_test=images[:40], y_test=labels[:40])
    output = tmp_path / 'prepared'
    prepare(source, output, n_clients=2, seed=42)
    return source, output


def test_partition_disjoint_reproducible_and_no_overwrite(partitions, tmp_path):
    source, first = partitions
    second = tmp_path / 'repeat'
    prepare(source, second, n_clients=2, seed=42)
    for split, total in [('train', 100), ('test', 40)]:
        indices = []
        for i in range(2):
            with np.load(first / f'client{i}/data.npz') as a, np.load(second / f'client{i}/data.npz') as b:
                np.testing.assert_array_equal(a[split + '_indices'], b[split + '_indices'])
                indices.extend(a[split + '_indices'].tolist())
                assert set(a['y_' + split]) == set(range(10))
        assert len(indices) == len(set(indices)) == total
    with pytest.raises(FileExistsError):
        prepare(source, first)
    # A execução de pesquisa deve rejeitar dados artificiais.
    with pytest.raises(ValueError, match='oficial'):
        validate_data(first)


def test_backprop_matches_numerical_gradient():
    model = MLP(3)
    rng = np.random.default_rng(4)
    x = rng.normal(size=(3, 784)).astype(np.float32)
    y = np.array([1, 2, 3])
    _, gradients = model.loss_and_gradients(x, y)
    for layer, index in [(0, (4, 5)), (1, (8,)), (2, (5, 2)), (3, (2,))]:
        original = model.weights[layer][index].copy()
        epsilon = 0.001
        model.weights[layer][index] = original + epsilon
        plus = model.loss_and_gradients(x, y)[0]
        model.weights[layer][index] = original - epsilon
        minus = model.loss_and_gradients(x, y)[0]
        model.weights[layer][index] = original
        np.testing.assert_allclose(gradients[layer][index], (plus - minus) / (2 * epsilon), atol=0.002, rtol=0.03)


def test_training_fedavg_and_clean_evaluation(partitions):
    _, folder = partitions
    clients, states, responses = [], {}, []
    args = {'seed': 42, 'epochs': 12, 'batch_size': 25, 'learning_rate': 0.2, 'attack': 'none'}
    # Exercita o configure real do cliente, mas não abre socket MQTT.
    with patch.object(FedNode, 'configure'):
        for i in range(2):
            client = MNISTClient()
            client.configure(f'client{i}', 'unused', str(folder / f'client{i}'), args)
            clients.append(client)
    for a, b in zip(clients[0].get_weights(), clients[1].get_weights()):
        np.testing.assert_array_equal(a, b)
    for client in clients:
        labels = client.y_train.copy()
        before = client.model.loss_and_gradients(client.x_train, client.y_train)[0]
        assert client.fit()
        after = client.model.loss_and_gradients(client.x_train, client.y_train)[0]
        assert after < before
        np.testing.assert_array_equal(client.y_train, labels)
        state = ClientState(client.client_id)
        state.set_dataset_info(client.dataset_info)
        states[client.client_id] = state
        responses.append(TrainingData(client.client_id, True, 0, client.get_weights()))
    expected = [(a + b) / 2 for a, b in zip(clients[0].get_weights(), clients[1].get_weights())]
    weights = FedAvg().aggregate(responses, states)
    for a, b in zip(expected, weights):
        np.testing.assert_allclose(a, b)
    for client in clients:
        client.update_weights(weights)
        cm = np.array(client.evaluate().get_metric('confusion_matrix'))
        assert cm.shape == (10, 10)
        assert cm.sum() == len(client.y_test)


def test_checkpoint_at_fixed_round_budget(tmp_path):
    server = MNISTServer()
    server.best_model_file = str(tmp_path / 'best.model')
    server.metrics_summary_file = str(tmp_path / 'metrics_summary.txt')
    server.target_metric = 'f1'
    server.last_model = TrainingData('server', True, 0, [np.ones(2)])
    assert not server.stop_condition(Metrics('GLOBAL', {'f1': 0.4}))
    server.last_model = TrainingData('server', True, 1, [np.zeros(2)])
    assert not server.stop_condition(Metrics('GLOBAL', {'f1': 0.2}))
    with np.load(tmp_path / 'best.model.npz') as saved:
        np.testing.assert_array_equal(saved['p0'], np.ones(2))
    assert (tmp_path / 'metrics_summary.txt').exists()


def test_server_ignores_stale_and_duplicate_metrics():
    server = MNISTServer()
    server.current_round = 1
    server.fed_clients['client0'] = ClientState('client0')
    def message(round_id):
        return SimpleNamespace(payload=Metrics('client0', {'round_id': round_id}).to_json().encode())
    server.on_client_metrics(message(0))
    assert not server.metrics_responses
    server.on_client_metrics(message(1))
    server.on_client_metrics(message(1))
    assert len(server.metrics_responses) == 1


@pytest.mark.parametrize('limit', [85, 95, None])
def test_requested_total_preserved_for_imbalanced_classes(limit):
    # Old per-class cap silently dropped samples at the full-data boundary.
    labels = np.repeat(np.arange(10), np.arange(5, 15))
    groups = stratified_partition(labels, 4, np.random.default_rng(42), limit)
    indices = np.concatenate(groups)
    expected = len(labels) if limit is None else limit
    assert len(indices) == len(set(indices.tolist())) == expected
    if expected == len(labels):
        np.testing.assert_array_equal(np.sort(indices), np.arange(len(labels)))
    again = stratified_partition(labels, 4, np.random.default_rng(42), limit)
    for first, second in zip(groups, again):
        np.testing.assert_array_equal(first, second)
