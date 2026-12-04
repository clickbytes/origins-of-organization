"""Reproduce the 2026-12-04 synthetic fresh-challenge arithmetic audit.

Reads archived solver ledgers without rerunning or importing the solver. The fixed
0.02 amol divisor is the protocol's manual concentration × flow × pulse dose.
Output is deterministic UTF-8 with LF endings, including CSV record separators.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import itertools
import json
from pathlib import Path

HISTORIES = ('A_then_B', 'B_then_A', 'simultaneous')
PARAMETERS = ('capacity_uM', 'koff_A_s', 'koff_B_s', 'kon_A_uM_inv_s', 'kon_B_uM_inv_s')
MULTIPLIERS = (0.5, 1.0, 2.0)
MANUAL_DOSE_AMOL = 1.0 * 10.0 * 2.0 * 0.001


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))


def residuals(ledger: list[dict]) -> list[float]:
    return [abs(x['initial_amol'] + x['in_amol'] - x['bulk_amol']
                - x['wall_amol'] - x['effluent_amol']) for x in ledger]


def verify_manifest(folder: Path) -> dict:
    manifest = read_json(folder / 'manifest.json')
    for name, digest in manifest['outputs_sha256'].items():
        require(Path(name).name == name, 'Artifact names must be local filenames')
        data = (folder / name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest, f'Hash mismatch: {name}')
        require(len(data) == manifest['outputs_bytes'][name], f'Size mismatch: {name}')
    return manifest


def audit(results: Path, out: Path) -> None:
    require(not out.exists(), 'Output directory must be new')
    design, controls = results / 'design', results / 'controls'
    manifest = verify_manifest(design)
    pilot = verify_manifest(controls)
    require(manifest.get('complete') is True, 'Cannot audit an incomplete design')
    require(manifest.get('completed_parameter_vectors') == 15, 'Expected 15 labelled vectors')
    require(pilot.get('pilot_status') == 'passed', 'Pilot must pass')
    require(manifest['pilot_manifest_sha256'] == hashlib.sha256(
        (controls / 'manifest.json').read_bytes()).hexdigest(), 'Pilot manifest differs')
    rows = read_csv(design / 'ofat.csv')
    expected = [(p, m, h) for p in PARAMETERS for m in MULTIPLIERS for h in HISTORIES]
    require([(r['parameter'], float(r['multiplier']), r['history']) for r in rows] == expected,
            'Expected the complete ordered 45-row matrix')
    raw, balances = {}, []
    vectors, steps, actual = collections.Counter(), collections.Counter(), collections.Counter()
    for path in sorted(design.glob('run-*.json')):
        value = read_json(path)
        require(value['status'] == 'computed', f'Incomplete raw run: {path.name}')
        scenario, result = value['scenario'], value['result']
        raw[path.name[4:-5]] = result
        vectors[tuple(scenario[k] for k in PARAMETERS)] += 1
        balances.extend(residuals(result['ledger']))
        intervals = result['manifest']['intervals']
        require([i['end_s'] for i in intervals] == [5, 10, 15, 17, 30], 'Phase boundaries differ')
        require(all(i['dt_s'] <= scenario['max_dt_s'] for i in intervals), 'Step exceeds requested cap')
        steps[scenario['max_dt_s']] += sum(i['steps'] for i in intervals)
        actual[max(i['dt_s'] for i in intervals)] += 1
    require(len(raw) == 90 and len(vectors) == 11 and sorted(vectors.values()) == [6]*10 + [30],
            'Expected 90 runs, 11 unique vectors and five repeated baselines')
    require(max(balances) <= 2e-10, 'Raw ledger balance failed')
    independent = []
    for row in rows:
        parameter, multiplier, history = row['parameter'], float(row['multiplier']), row['history']
        values = []
        for dt in (0.005, 0.01):
            endpoints = [x for x in raw[f'{parameter}-{multiplier:g}-{history}-{dt:g}']['ledger']
                         if x['label'] == 'fresh_A' and x['time_s'] == 30]
            require(len(endpoints) == 1, 'Expected one fresh endpoint')
            endpoint = endpoints[0]
            require(abs(endpoint['delivered_dose_amol'] - MANUAL_DOSE_AMOL) < 1e-14, 'Dose differs')
            values.append(endpoint['wall_amol'] / MANUAL_DOSE_AMOL)
        require(abs(values[0] - float(row['retention_fine'])) < 1e-15 and
                abs(values[1] - float(row['retention_coarse'])) < 1e-15, 'Retention arithmetic differs')
        independent.append({'parameter': parameter, 'multiplier': multiplier, 'history': history,
                            'fresh_wall_amol': values[0] * MANUAL_DOSE_AMOL,
                            'dose_amol': MANUAL_DOSE_AMOL, 'retention_fine': values[0],
                            'retention_coarse': values[1], 'step_halving_change': abs(values[0]-values[1])})
    lookup = {(x['parameter'], x['multiplier'], x['history']): x for x in independent}
    pairs = []
    for parameter in PARAMETERS:
        for multiplier in MULTIPLIERS:
            threshold = 10 * max(lookup[parameter, multiplier, h]['step_halving_change'] for h in HISTORIES)
            for a, b in itertools.combinations(HISTORIES, 2):
                x, y = lookup[parameter, multiplier, a], lookup[parameter, multiplier, b]
                delta = abs(x['retention_fine'] - y['retention_fine'])
                epsilon = x['step_halving_change'] + y['step_halving_change']
                pairs.append({'parameter': parameter, 'multiplier': multiplier, 'history_a': a,
                              'history_b': b, 'delta': delta, 'resolution_threshold': threshold,
                              'resolved': delta > threshold, 'allocated_epsilon_num': epsilon,
                              'equal_history_u_strict_upper': (delta-epsilon)/2})
    archived = read_csv(design / 'contrasts.csv')
    require(len(archived) == len(pairs) == 45, 'Expected all 45 contrasts')
    for x, y in zip(pairs, archived):
        require((x['parameter'], x['multiplier'], x['history_a'], x['history_b']) ==
                (y['parameter'], float(y['multiplier']), y['history_a'], y['history_b']), 'Pair identity differs')
        require(abs(x['delta'] - float(y['fractional_contrast'])) < 1e-15 and
                str(x['resolved']) == y['resolved'], 'Contrast arithmetic differs')
    baseline = {h: lookup['capacity_uM', 1.0, h]['retention_fine'] for h in HISTORIES}
    ranks = sorted([{'parameter': p, 'max_absolute_delta_retention': max(
        abs(x['retention_fine']-baseline[x['history']]) for x in independent if x['parameter'] == p)}
        for p in PARAMETERS], key=lambda x: (-x['max_absolute_delta_retention'], x['parameter']))
    require(ranks == [{'parameter': r['parameter'], 'max_absolute_delta_retention':
                       float(r['max_absolute_delta_retention'])} for r in read_csv(design / 'ranking.csv')],
            'Ranking arithmetic differs')
    pilot_cases = read_json(controls / 'pilot-cases.json')
    require(len(pilot_cases) == 6, 'Expected six pilot cases')
    pilot_balance = max(r for case in pilot_cases for r in residuals(case['ledger']))
    require(pilot_balance <= 2e-10, 'Pilot balance failed')
    summary = {
        'date': '2026-12-04', 'complete': True, 'rows': len(independent), 'labelled_vectors': 15,
        'unique_vectors': len(vectors), 'raw_runs': len(raw), 'baseline_repetitions': 5,
        'independent_max_balance_amol': max(balances),
        'max_step_halving_change': max(x['step_halving_change'] for x in independent),
        'resolved_pairs': sum(x['resolved'] for x in pairs), 'all_pairs': len(pairs),
        'total_steps_by_requested_dt_s': dict(steps), 'run_counts_by_actual_max_dt_s': dict(actual),
        'baseline_retention': baseline, 'ranking': ranks,
        'design_hashed_output_bytes': sum(manifest['outputs_bytes'].values()),
        'design_directory_bytes_including_manifest': sum(p.stat().st_size for p in design.iterdir()),
        'controls_directory_bytes_including_manifest': sum(p.stat().st_size for p in controls.iterdir()),
        'method': 'Raw ledger endpoint wall_amol / manual fresh dose 0.02; independent per-label/time inventory subtraction, pairwise absolute differences, step-change sums and baseline-relative maxima. Epsilon allocated exactly to pair step-change sum; not a rigorous bound.',
        'independent_pilot_max_balance_amol': pilot_balance,
    }
    out.mkdir(parents=True, exist_ok=False)
    for name, content in [('independent-retention.csv', independent), ('independent-contrasts.csv', pairs)]:
        with (out / name).open('w', encoding='utf-8', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(content[0]), lineterminator='\n')
            writer.writeheader()
            writer.writerows(content)
    (out / 'independent-audit.json').write_text(
        json.dumps(summary, indent=2, allow_nan=False) + '\n', encoding='utf-8', newline='\n')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    audit(args.results, args.out)


if __name__ == '__main__':
    main()
