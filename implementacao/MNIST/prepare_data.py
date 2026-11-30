"""Baixa o MNIST oficial e cria partições IID estratificadas e disjuntas."""
import argparse
import hashlib
import json
from pathlib import Path
import urllib.request
import urllib.error

import numpy as np

BASE = Path(__file__).resolve().parent
URL = 'https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz'
SHA256 = '731c5ac602752760c8e48fbffcf8c3b850d9dc2a2aedcf2cc48468fc17b673d1'


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def stratified_partition(labels, n_clients, rng, limit=None):
    """Cada classe é embaralhada e distribuída sem reposição entre clientes."""
    if n_clients < 1:
        raise ValueError('n_clients deve ser positivo')
    if limit is not None and (limit < 10 * n_clients or limit > len(labels)):
        raise ValueError('O limite deve estar entre 10*n_clients e o total de amostras')
    counts = np.bincount(labels, minlength=10)
    quotas = counts.copy()
    if limit is not None:
        # A requested total is exact, including when some classes have fewer
        # examples than total/10. Redistribute their unused quota to others.
        quotas = np.minimum(counts, limit // 10 + (np.arange(10) < limit % 10))
        remaining = int(limit - quotas.sum())
        while remaining:
            for label in range(10):
                if remaining and quotas[label] < counts[label]:
                    quotas[label] += 1
                    remaining -= 1
    groups = [[] for _ in range(n_clients)]
    for label in range(10):
        indices = rng.permutation(np.flatnonzero(labels == label))
        indices = indices[:quotas[label]]
        if len(indices) < n_clients:
            raise ValueError('Cada classe precisa ter pelo menos uma amostra por cliente')
        for group, part in zip(groups, np.array_split(indices, n_clients)):
            group.extend(part.tolist())
    return [rng.permutation(group).astype(np.int64) for group in groups]


def prepare(source, output, n_clients=4, seed=42, train_limit=None, test_limit=None):
    source, output = Path(source), Path(output)
    # Valida tudo antes de escrever. Nunca reutiliza uma pasta de saída existente.
    if output.exists():
        raise FileExistsError(f'A saída já existe: {output}. Escolha outra pasta.')
    with np.load(source, allow_pickle=False) as data:
        arrays = {key: data[key] for key in ('x_train', 'y_train', 'x_test', 'y_test')}
    for split in ('train', 'test'):
        x, y = arrays['x_' + split], arrays['y_' + split]
        if x.shape != (len(y), 28, 28) or y.ndim != 1:
            raise ValueError(f'Formato inválido no conjunto {split}')
        if x.dtype != np.uint8 or not np.issubdtype(y.dtype, np.integer) or np.any((y < 0) | (y > 9)):
            raise ValueError('Esperados pixels uint8 e rótulos inteiros de 0 a 9')
    rng = np.random.default_rng(seed)
    train_parts = stratified_partition(arrays['y_train'], n_clients, rng, train_limit)
    test_parts = stratified_partition(arrays['y_test'], n_clients, rng, test_limit)
    manifest = {'schema_version': 1, 'dataset': 'MNIST', 'source_sha256': sha256(source),
                'official_source': sha256(source) == SHA256, 'seed': seed,
                'n_clients': n_clients, 'distribution': 'iid_stratified',
                'train_total': sum(map(len, train_parts)), 'test_total': sum(map(len, test_parts)),
                'partitioner': 'exact_quota_v2', 'clients': []}
    output.mkdir(parents=True)
    for i, (train_ids, test_ids) in enumerate(zip(train_parts, test_parts)):
        folder = output / f'client{i}'
        folder.mkdir()
        np.savez_compressed(folder / 'data.npz',
                            x_train=arrays['x_train'][train_ids], y_train=arrays['y_train'][train_ids],
                            x_test=arrays['x_test'][test_ids], y_test=arrays['y_test'][test_ids],
                            train_indices=train_ids, test_indices=test_ids)
        manifest['clients'].append({'id': folder.name, 'train_samples': len(train_ids),
                                   'test_samples': len(test_ids),
                                   'train_classes': np.bincount(arrays['y_train'][train_ids], minlength=10).tolist(),
                                   'test_classes': np.bincount(arrays['y_test'][test_ids], minlength=10).tolist(),
                                   'data_sha256': sha256(folder / 'data.npz')})
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=BASE / 'dataset/mnist.npz')
    parser.add_argument('--output', type=Path, default=BASE / 'prepared/seed42-n4-exact')
    parser.add_argument('--download', action='store_true')
    parser.add_argument('--clients', type=int, default=4)
    parser.add_argument('--seed', type=int, default=42)
    parser.add_argument('--train-limit', type=int)
    parser.add_argument('--test-limit', type=int)
    args = parser.parse_args()
    if not args.source.exists():
        if not args.download:
            parser.error('MNIST não encontrado. Use --download ou --source com o arquivo oficial.')
        args.source.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.source.with_suffix('.download')
        try:
            with urllib.request.urlopen(URL, timeout=60) as response, temporary.open('wb') as target:
                import shutil
                shutil.copyfileobj(response, target)
            if sha256(temporary) != SHA256:
                raise ValueError('Checksum do download não corresponde ao MNIST oficial')
            temporary.replace(args.source)
        except (urllib.error.URLError, TimeoutError) as exc:
            parser.error(f'Não foi possível baixar MNIST: {exc}. Tente no terminal com acesso à internet.')
        finally:
            temporary.unlink(missing_ok=True)
    if sha256(args.source) != SHA256:
        parser.error('O arquivo não corresponde ao MNIST oficial (SHA-256 diferente).')
    manifest = prepare(args.source, args.output, args.clients, args.seed, args.train_limit, args.test_limit)
    for item in manifest['clients']:
        print(f"{item['id']}: treino={item['train_samples']}, teste={item['test_samples']}")
    print(f'Partições salvas em {args.output.resolve()}')


if __name__ == '__main__':
    main()
