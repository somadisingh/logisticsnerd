"""Retrospective training noise, matched coverage and conversation diagnostics."""
from collections import Counter, defaultdict
import json
import math
from statistics import correlation, mean, pstdev

import numpy as np
from safetensors.numpy import load_file

from parcel6_train import ARMS, REPORT, WORK, digest, ev, lab, seal, verify


def logloss(logits, target):
    top = max(logits)
    return top - logits[target] + math.log(sum(math.exp(v - top) for v in logits))


def noise(steps, groups, reference):
    hard = [sum(reference[k][0] < reference[k][1] for k in g) for g in groups]
    loss = [s['loss'] for s in steps]
    norm = [s['update_norm'] for s in steps]
    if [len(g) for g in groups] != [s['pairs'] for s in steps] or len(groups) % 3:
        raise ValueError('Unexpected schedule')
    # Compare equal thirds. All statistics on steps, including the final short batch.
    thirds = []
    width = len(groups)//3
    for i in range(0, len(groups), width):
        part = slice(i, i+width)
        thirds.append(dict(loss=mean(loss[part]), sd=pstdev(loss[part]), update=mean(norm[part])))
    # Remove a separate intercept for each consecutive ten-update block.
    def centered(x):
        return [v - mean(x[i:i+10]) for i in range(0, len(x), 10) for v in x[i:i+10]]
    return dict(thirds=thirds, min=min(loss), max=max(loss), norm_range=[min(norm), max(norm)],
                difficulty_r=correlation(loss, hard), within_blocks_r=correlation(centered(loss), centered(hard)),
                update_r=correlation(loss, norm), hardest_reference_count=sum(hard),
                by_difficulty=[dict(misranked=n, batches=hard.count(n),
                                    mean_loss=mean(v for v, count in zip(loss, hard) if count == n))
                               for n in sorted(set(hard))],
                peaks=[dict(step=i+1, loss=loss[i], misranked=hard[i], update=norm[i])
                       for i in sorted(range(len(loss)), key=lambda j: -loss[j])[:5]])


def tensor_vector(path):
    arrays = load_file(str(path/'adapters.safetensors'))
    return np.concatenate([arrays[k].ravel().astype(float) for k in sorted(arrays)])


def name_contrasts():
    audit = ev.read(REPORT/'name-audit.json')
    if audit['lock'] != lab.sha(REPORT/'training-lock.json'):
        raise ValueError('Changed name audit inputs')
    pairs = {r['id']: r for r in ev.read(REPORT/'pairs.json')
             if r['task'] == 'coverage' and r['contrast'] == 'coverage'
             and 'unknown name' in (r['chosen']['coverage'], r['rejected']['coverage'])}
    if list(pairs) != audit['rows']:
        raise ValueError('Missing name contrasts')
    sources = {'previous': audit['paths']['dpo'][0]}
    sources.update({arm: audit['paths'][arm][-1] for arm in ARMS})
    records = {}
    for m, data in sources.items():
        grouped = defaultdict(list)
        for row, (x,y), (nx,ny) in zip(pairs.values(), data['training_logps'], audit['tokens'], strict=True):
            grouped[row['chosen']['coverage']].append((x, y, x-y, x/nx-y/ny))
        records[m] = {}
        for group, items in grouped.items():
            x, y, margins, adjusted = zip(*items)
            records[m][group] = dict(n=len(x), chosen_logp=mean(x), rejected_logp=mean(y),
                chosen_preferred=sum(v > 0 for v in margins), mean_margin=mean(margins),
                length_normalized_preferred=sum(v > 0 for v in adjusted), per_token_margin=mean(adjusted))
    return records


def diagnostics():
    control, _ = verify()
    training = ev.read(REPORT/'training.json')
    reference = ev.read(WORK/'reference.json')
    order = ev.read(REPORT/'training-lock.json')['order']
    probe = ev.read(REPORT/'landscape.json')
    if (digest(reference) != training['reference'] or digest(ev.read(WORK/'probe-inputs.json')) != probe['source']
            or probe['lock'] != lab.sha(REPORT/'evaluation-lock.json')):
        raise ValueError('Diagnostic inputs changed')
    for name, h in ev.read(REPORT/'results.json')['reports'].items():
        if lab.sha(REPORT/name) != h:
            raise ValueError('Changed results')
    fresh = ev.read(REPORT/'fresh.json')
    base = tensor_vector(control)
    vectors, losses = [], []
    results = {}
    for arm in ARMS:
        run = training['runs'][arm]
        if lab.sha(WORK/arm/'adapters.safetensors') != run['adapter']:
            raise ValueError('Checkpoint changed')
        delta = tensor_vector(WORK/arm) - base
        vectors.append(delta)
        losses.append([s['loss'] for s in run['steps']])
        path = probe['paths'][arm]
        rows = probe['probes']
        points, nll = [], []
        for p in path:
            errors = [logloss(z, probe['choices'].index(r['expected']))
                      for z, r in zip(p['choice_logits'], rows, strict=True)]
            if not math.isclose(mean(errors), p['coverage_nll'], abs_tol=1e-5):
                raise ValueError('Unmatched coverage likelihood')
            nll.append(errors)
            points.append(dict(alpha=p['alpha'], train_loss=p['losses'][arm], nll=mean(errors),
                               accuracy=p['correct']/len(rows), unknown=p['choices'].count('unknown name'),
                               mean_chosen=mean(x for x, _ in p['training_logps']),
                               mean_rejected=mean(y for _, y in p['training_logps'])))
        agreement = {m: sum(r['observed'][m] == choice for r, choice in zip(rows, p['choices'], strict=True))
                     for m, p in [('previous', path[0]), (arm, path[-1])]}
        # Aggregate by conversation first. Only compare conversations with
        # matching inputs. Use actual application outcomes at both endpoints.
        diffs = defaultdict(list)
        for i, r in enumerate(rows):
            diffs[r['id'].split('/')[0]].append(nll[-1][i]-nll[0][i])
        case_loss = [mean(v) for v in diffs.values()]
        passed = lambda m, key: int(fresh['runs'][m]['outcomes'][key] == 'passed')
        gains = [passed(arm, k) - passed('previous', k) for k in diffs]
        family = {c['id']: c['family'] for c in fresh['cases']}
        clusters = defaultdict(list)
        for k, change, gain in zip(diffs, case_loss, gains, strict=True):
            clusters[family[k]].append((change, gain))
        cluster_means = [(mean(x), mean(y)) for x, y in (zip(*items) for items in clusters.values())]
        first_errors = {}
        for name in ('fresh','everyday','regression'):
            result = ev.read(REPORT/f'{name}.json')['comparisons'][arm+'_vs_previous']
            changed = [result['changes'][k]['first'] for k in result['losses']]
            first_errors[name] = dict(lost=len(changed), available_to_unknown=sum(
                c.get('before', {}).get('coverage') == 'available'
                and c.get('after', {}).get('coverage') == 'unknown name' for c in changed))
        results[arm] = dict(noise=noise(run['steps'], order, reference), points=points,
                            weight_distance=float(np.linalg.norm(delta)), first_errors=first_errors,
                            endpoint_agreement=agreement, cases=len(case_loss), families=len(clusters),
                            case_r=correlation(case_loss, gains), family_r=correlation(*zip(*cluster_means)),
                            family_means=dict(zip(clusters, cluster_means)),
                            path_loss_accuracy_r=correlation([p['train_loss'] for p in points],
                                                             [p['accuracy'] for p in points]),
                            path_loss_nll_r=correlation([p['train_loss'] for p in points],
                                                        [p['nll'] for p in points]))
    result = dict(training=lab.sha(REPORT/'training.json'), landscape=lab.sha(REPORT/'landscape.json'),
                  loss_r=correlation(*losses), difference_r=correlation(*(np.diff(x).tolist() for x in losses)),
                  displacement_cosine=float(np.dot(*vectors)/math.prod(np.linalg.norm(v) for v in vectors)),
                  arms=results)
    seal(REPORT/'diagnostics.json', result)
    name_results = name_contrasts()
    seal(REPORT/'name-summary.json', name_results)
    print(json.dumps(name_results, indent=2))


if __name__ == '__main__':
    diagnostics()
