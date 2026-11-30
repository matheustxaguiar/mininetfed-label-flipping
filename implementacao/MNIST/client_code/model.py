"""MLP 784 -> 128 (ReLU) -> 10, com softmax e entropia cruzada."""
import numpy as np


class MLP:
    def __init__(self, seed=42):
        rng = np.random.default_rng(seed)
        self.weights = [(rng.standard_normal((784, 128)) * np.sqrt(2 / 784)).astype(np.float32),
                        np.zeros(128, dtype=np.float32),
                        (rng.standard_normal((128, 10)) * np.sqrt(2 / 128)).astype(np.float32),
                        np.zeros(10, dtype=np.float32)]

    def forward(self, x):
        w1, b1, w2, b2 = self.weights
        hidden = np.maximum(x @ w1 + b1, 0)
        return hidden, hidden @ w2 + b2

    def loss_and_gradients(self, x, y):
        hidden, logits = self.forward(x)
        logits = logits - logits.max(axis=1, keepdims=True)
        log_normalizer = np.log(np.exp(logits).sum(axis=1, keepdims=True))
        loss = float(np.mean(log_normalizer[:, 0] - logits[np.arange(len(y)), y]))
        delta = np.exp(logits - log_normalizer)
        delta[np.arange(len(y)), y] -= 1
        delta /= len(y)
        hidden_delta = (delta @ self.weights[2].T) * (hidden > 0)
        return loss, [x.T @ hidden_delta, hidden_delta.sum(axis=0),
                      hidden.T @ delta, delta.sum(axis=0)]

    def train_batch(self, x, y, learning_rate):
        loss, gradients = self.loss_and_gradients(x, y)
        for weight, gradient in zip(self.weights, gradients):
            weight -= learning_rate * gradient
        return loss

    def set_weights(self, weights):
        if len(weights) != len(self.weights):
            raise ValueError('Quantidade de parâmetros incompatível')
        for expected, value in zip(self.weights, weights):
            if expected.shape != np.shape(value) or not np.isfinite(value).all():
                raise ValueError('Formato ou valores de parâmetros inválidos')
        self.weights = [np.array(value, dtype=np.float32, copy=True) for value in weights]
