"""Cliente MNIST com corrupção fixa e auditável somente no treino."""
import hashlib
import json
import threading
import time
from pathlib import Path
import numpy as np
from model import MLP
from attacks import poison_labels
from mininetfed.core.nodes.fed_client import FedClient
from mininetfed.core.nodes.fed_node import FedTopics
from mininetfed.core.dto.dataset_info import DatasetInfo
from mininetfed.core.dto.metrics import Metrics, MetricType


class MNISTClient(FedClient):
    def __init__(self):
        super().__init__()
        self.registration_accepted = threading.Event()

    def on_client_accepted(self, message):
        payload = json.loads(message.payload.decode('utf-8'))
        super().on_client_accepted(message)
        if payload['client_id'] == self.client_id and payload['accepted']:
            self.registration_accepted.set()

    def run(self):
        # The first REGISTER can precede the server's subscription. Retry until ACK.
        self.start_communication_loop()
        try:
            if not self.wait_until_connected(timeout=5.0):
                raise RuntimeError('Cliente não conectou ao broker MQTT')
            self.spnfl_logger.info('INIT_EXPERIMENT')
            deadline = time.monotonic() + 45.0
            attempts = 0
            while not self.registration_accepted.is_set() and not self.stop:
                if time.monotonic() >= deadline:
                    raise RuntimeError('Servidor não confirmou registro em 45 segundos')
                attempts += 1
                self.publish_to(FedTopics.CLIENT_REGISTER, self.client_info.to_json())
                self.logger.info('Tentativa de registro %s', attempts)
                self.registration_accepted.wait(timeout=1.0)
            self.spnfl_logger.info('T_ARRIVAL')
            while not self.stop:
                time.sleep(0.2)
        finally:
            self.stop_communication_loop()

    def configure(self, client_id, broker_addr, client_folder, client_args):
        self.settings = dict(client_args or {})
        self.epochs = int(self.settings.get('epochs', 1))
        self.batch_size = int(self.settings.get('batch_size', 128))
        self.learning_rate = float(self.settings.get('learning_rate', 0.05))
        if self.epochs < 1 or self.batch_size < 1 or not np.isfinite(self.learning_rate) or self.learning_rate <= 0:
            raise ValueError('Hiperparâmetros inválidos')
        super().configure(client_id, broker_addr, client_folder, client_args)

    def prepare_data(self, path_to_data):
        with np.load(Path(path_to_data) / 'data.npz', allow_pickle=False) as data:
            self.x_train = data['x_train'].reshape(-1, 784).astype(np.float32) / 255
            self.y_train = data['y_train'].astype(np.int64)
            self.x_test = data['x_test'].reshape(-1, 784).astype(np.float32) / 255
            self.y_test = data['y_test'].astype(np.int64)
            train_indices = data['train_indices'].copy()
        self.y_train, audit = poison_labels(
            self.y_train, attack=self.settings.get('attack', 'none'),
            count=self.settings.get('poison_count'),
            seed=int(self.settings.get('attack_seed', self.settings.get('seed', 42))),
            client_id=self.client_id, source=int(self.settings.get('source_class', 1)),
            target=int(self.settings.get('target_class', 7)))
        audit['changed_official_train_indices'] = train_indices[audit['changed_local_indices']].tolist()
        audit['clean_test_labels_sha256'] = hashlib.sha256(self.y_test.tobytes()).hexdigest()
        (Path(path_to_data) / 'attack_audit.json').write_text(json.dumps(audit, indent=2) + '\n')
        # Todos começam com os mesmos pesos; só a ordem dos lotes varia por cliente.
        seed = int(self.settings.get('seed', 42))
        self.model = MLP(seed)
        client_seed = int.from_bytes(hashlib.sha256(self.client_id.encode()).digest()[:4], 'little')
        self.rng = np.random.default_rng([seed, client_seed])
        return DatasetInfo(self.client_id, len(self.y_train))

    def set_client_info(self, client_info):
        return client_info

    def fit(self):
        try:
            for _ in range(self.epochs):
                order = self.rng.permutation(len(self.y_train))
                for start in range(0, len(order), self.batch_size):
                    batch = order[start:start + self.batch_size]
                    loss = self.model.train_batch(self.x_train[batch], self.y_train[batch], self.learning_rate)
                    if not np.isfinite(loss):
                        raise ValueError('Treinamento produziu perda não finita')
            return True
        except Exception:
            self.logger.exception('Falha no treinamento MNIST')
            return False

    def evaluate(self):
        cm = np.zeros((10, 10), dtype=np.int64)
        for start in range(0, len(self.y_test), self.batch_size):
            x = self.x_test[start:start + self.batch_size]
            y = self.y_test[start:start + self.batch_size]
            predictions = self.model.forward(x)[1].argmax(axis=1)
            np.add.at(cm, (y, predictions), 1)
        return Metrics(self.client_id, {MetricType.CONFUSION_MATRIX: cm.tolist(),
                                       'round_id': self.current_round})

    def get_weights(self):
        return [weight.copy() for weight in self.model.weights]

    def update_weights(self, global_weights):
        self.model.set_weights(global_weights)
