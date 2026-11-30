"""Servidor All/FedAvg, orçamento fixo de rodadas e checkpoint do melhor F1."""
from mininetfed.core.nodes.fed_server import FedServer, save_weights
from mininetfed.core.dto.metrics import Metrics
from mininetfed.core.dto.client_info import ClientInfo
from mininetfed.core.nodes.fed_node import FedTopics
import json
import time
from pathlib import Path
import numpy as np
from aggregation import coordinate_median


class MNISTServer(FedServer):
    def configure(self, server_id, broker_addr, server_folder, server_args):
        self.aggregation_rule = server_args.get('aggregation_rule', 'fedavg')
        if self.aggregation_rule not in {'fedavg', 'median'}:
            raise ValueError('Agregador desconhecido')
        self.output_folder = Path(server_folder)
        super().configure(server_id, broker_addr, server_folder, server_args)

    def on_client_weights(self, message):
        from mininetfed.core.dto.training_data import TrainingData
        response = TrainingData.from_json(message.payload.decode('utf-8'))
        if response.get_node_id() not in self.fed_clients or response.get_round_id() != self.current_round:
            return
        if any(r.get_node_id() == response.get_node_id() for r in self.training_responses):
            return
        super().on_client_weights(message)

    def aggregate_model(self, training_responses, clients_state):
        # Ordem estável evita diferenças de soma por ordem de chegada MQTT.
        responses = sorted(training_responses, key=lambda r: r.get_node_id())
        start = time.perf_counter()
        rule = getattr(self, 'aggregation_rule', 'fedavg')
        if rule == 'median':
            weights = coordinate_median([r.get_weights() for r in responses])
        else:
            weights = super().aggregate_model(responses, clients_state)
        self.last_aggregation_seconds = time.perf_counter() - start
        if hasattr(self, 'output_folder'):
            with (self.output_folder / 'aggregation_audit.jsonl').open('a') as stream:
                stream.write(json.dumps({'round': self.current_round, 'aggregation': rule,
                    'clients': [r.get_node_id() for r in responses],
                    'aggregation_seconds': self.last_aggregation_seconds}) + '\n')
        return weights

    def aggregate_metrics(self, clients_metrics, n_samples):
        metrics = super().aggregate_metrics(clients_metrics, n_samples)
        if hasattr(self, 'output_folder'):
            cm = np.asarray(metrics.get_metric('confusion_matrix'), dtype=np.int64)
            source = int(self.server_args.get('source_class', 1))
            target = int(self.server_args.get('target_class', 7))
            record = {'round': self.current_round, 'metrics': metrics.get_all_metrics(),
                      'source_class': source, 'target_class': target,
                      'source_to_target_rate': float(cm[source, target] / cm[source].sum())
                          if cm[source].sum() else None,
                      'aggregation_seconds': self.last_aggregation_seconds}
            with (self.output_folder / 'round_metrics.jsonl').open('a') as stream:
                stream.write(json.dumps(record) + '\n')
        return metrics

    def on_client_register(self, message):
        # Retrying REGISTER must not replace a state that is already READY.
        info = ClientInfo.from_json(message.payload.decode('utf-8'))
        client_id = info.get_client_id()
        if client_id in self.fed_clients:
            self.publish_to(FedTopics.CLIENT_ACCEPTED,
                            json.dumps({'client_id': client_id, 'accepted': True}))
            return
        super().on_client_register(message)

    def on_client_metrics(self, message):
        metrics = Metrics.from_json(message.payload.decode('utf-8'))
        if metrics.get_all_metrics().get('round_id') != self.current_round:
            return
        if metrics.client_id not in self.fed_clients:
            return
        if any(item.client_id == metrics.client_id for item in self.metrics_responses):
            return
        super().on_client_metrics(message)

    def stop_condition(self, agg_metrics):
        score = agg_metrics.get_metric(self.target_metric)
        if self.best_model is None or score > self.best_target_metric:
            self.best_target_metric = score
            self.best_model = self.last_model
            self.best_metrics = agg_metrics
            save_weights(self.best_model_file, self.best_model.get_weights())
            self.best_metrics.save_summary(self.metrics_summary_file)
        print(f'[MNIST] round={self.current_round} f1_macro={score:.4f}', flush=True)
        return False  # Limite de rodadas controlado pelo loop da classe base.

    def run(self):
        super().run()
        if len(self.learning_curve_rows) != self.num_rounds:
            raise RuntimeError('Experimento incompleto: quantidade de rodadas inesperada')
