"""Distribui um orçamento GLOBAL exato entre clientes explicitamente escolhidos."""
import numpy as np
from client_code.attacks import poison_labels


def build_attack_plan(folder, manifest, attack, attackers, budget, attack_seed, source=1, target=7):
    ids = [c['id'] for c in manifest['clients']]
    if len(set(attackers)) != len(attackers) or not set(attackers) <= set(ids):
        raise ValueError('Lista de atacantes inválida ou repetida')
    if attack == 'none' and (attackers or budget not in (None, 0)):
        raise ValueError('Controle limpo não aceita atacantes/orçamento')
    if attack != 'none' and not attackers:
        raise ValueError('Informe ao menos um atacante')
    if budget is not None and budget < 0:
        raise ValueError('Orçamento negativo')
    if attack != 'none' and budget is not None and budget < len(attackers):
        raise ValueError('Cada atacante deve alterar ao menos um exemplo')
    ordered = sorted(attackers)
    quotas = {} if budget is None or not ordered else {
        cid: budget // len(ordered) + (i < budget % len(ordered)) for i, cid in enumerate(ordered)}
    plan, audits, global_ids = {}, {}, []
    for cid in ids:
        settings = {'attack': attack if cid in attackers else 'none', 'attack_seed': attack_seed,
                    'source_class': source, 'target_class': target,
                    'poison_count': quotas.get(cid) if cid in attackers else 0}
        with np.load(folder / cid / 'data.npz', allow_pickle=False) as data:
            _, audit = poison_labels(data['y_train'].astype(np.int64),
                settings['attack'], settings['poison_count'], attack_seed, cid, source, target)
            selected = data['train_indices'][audit['changed_local_indices']].tolist()
        global_ids.extend(selected)
        audit['changed_official_train_indices'] = selected
        plan[cid], audits[cid] = settings, audit
    if len(set(global_ids)) != len(global_ids):
        raise ValueError('Um exemplo oficial foi contado em mais de um atacante')
    if budget is not None and len(global_ids) != budget:
        raise ValueError('Total de alterações difere do orçamento global')
    total = sum(c['train_samples'] for c in manifest['clients'])
    return plan, {'attack': attack, 'attackers': ordered, 'global_changed_samples': len(global_ids),
        'global_train_samples': total, 'global_corruption_rate': len(global_ids) / total,
        'attacker_fraction': len(ordered) / len(ids), 'clients': audits}
