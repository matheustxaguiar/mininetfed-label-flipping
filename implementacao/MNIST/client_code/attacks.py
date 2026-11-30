"""Corrupção fixa de rótulos de TREINO; nunca altera o array recebido."""
import hashlib
import numpy as np


def poison_labels(labels, attack='none', count=None, seed=42, client_id='client0',
                  source=1, target=7):
    original = np.asarray(labels)
    if original.ndim != 1 or original.dtype.kind not in 'iu' or np.any((original < 0) | (original > 9)):
        raise ValueError('Esperados rótulos inteiros de 0 a 9')
    if attack not in {'none', 'collapse', 'targeted', 'random-wrong'}:
        raise ValueError('Ataque desconhecido')
    if source not in range(10) or target not in range(10) or source == target:
        raise ValueError('Classes de origem/destino inválidas')
    if seed < 0 or (count is not None and (not isinstance(count, int) or count < 0)):
        raise ValueError('Seed e quantidade devem ser inteiros não negativos')
    eligible = np.flatnonzero(original == source) if attack == 'targeted' else np.arange(len(original))
    if attack == 'none':
        eligible = np.array([], dtype=np.int64)
    n = len(eligible) if count is None else count
    if n > len(eligible):
        raise ValueError(f'Orçamento {n} excede {len(eligible)} rótulos elegíveis em {client_id}')
    client_seed = int.from_bytes(hashlib.sha256(client_id.encode()).digest()[:4], 'little')
    # Fluxo independente do RNG usado para embaralhar lotes.
    rng = np.random.default_rng([seed, client_seed, 0xA77AC])
    # Prefixos da mesma permutação: doses menores são subconjuntos das maiores.
    indices = np.sort(rng.permutation(eligible)[:n])
    poisoned = original.copy()
    if attack == 'targeted':
        poisoned[indices] = target
    elif attack == 'collapse':
        poisoned[indices] = np.where(original[indices] == 0, 1, 0)
    elif attack == 'random-wrong':
        poisoned[indices] = (original[indices] + rng.integers(1, 10, size=n)) % 10
    changed = np.flatnonzero(poisoned != original)
    if len(changed) != n:
        raise ValueError('Quantidade efetivamente alterada difere do orçamento')
    audit = {'attack': attack, 'attack_seed': seed, 'client_id': client_id,
             'source_class': source, 'target_class': target, 'train_samples': len(original),
             'eligible_samples': len(eligible), 'changed_samples': n,
             'local_corruption_rate': n / len(original) if len(original) else 0,
             'counts_before': np.bincount(original, minlength=10).tolist(),
             'counts_after': np.bincount(poisoned, minlength=10).tolist(),
             'changed_local_indices': changed.tolist(),
             'labels_before_sha256': hashlib.sha256(original.tobytes()).hexdigest(),
             'labels_after_sha256': hashlib.sha256(poisoned.tobytes()).hexdigest()}
    return poisoned, audit
