"""Mediana por coordenada dos modelos locais, com um voto por cliente."""
import numpy as np


def coordinate_median(models):
    if not models or not models[0]:
        raise ValueError('Nenhum modelo para agregar')
    shapes = [np.shape(layer) for layer in models[0]]
    for model in models:
        if len(model) != len(shapes):
            raise ValueError('Quantidade de camadas incompatível')
        for value, shape in zip(model, shapes):
            if np.shape(value) != shape or not np.isfinite(value).all():
                raise ValueError('Formato ou valor não finito no modelo')
    # np.median usa a média dos dois centrais quando N é par.
    return [np.median(np.stack([m[i] for m in models]), axis=0).astype(np.float32)
            for i in range(len(shapes))]
