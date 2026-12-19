"""Check bounded store-buffering models in the installed Linux reference."""
import json
from pathlib import Path

from ailig.shared_memory_0_4 import explore_shared


def campaign(root):
    counts = {
        ('tasks', False): (0, 1, 1, 4),
        ('tasks', True): (0, 1, 1, 18),
        ('tso', False): (18, 22, 22, 18),
        ('tso', True): (0, 5, 5, 60),
    }
    schedules = 0
    cases = 0
    for (model, fenced), weights in counts.items():
        program = json.loads((root / f'm5_shared_{model}.json').read_bytes())
        if fenced:
            for task in program['tasks']:
                task['operations'].insert(1, dict(id='sync', op='atomic.fence', order='seq_cst'))
        for left, right in ((1, 1), (2, 3), (255, 256), (2**64 - 1, 2**63)):
            program['tasks'][0]['argument'] = left
            program['tasks'][1]['argument'] = right
            report = explore_shared(program)['exploration']
            outcomes = report['outcomes']
            pairs = [(0, 0), (0, left), (right, 0), (right, left)]
            expected = {pair: weight for pair, weight in zip(pairs, weights) if weight}
            actual = {tuple(row['results']): row['count'] for row in outcomes}
            if (actual != expected or len(outcomes) != len(expected)
                    or report['schedules'] != sum(weights)
                    or any(row['cells'] != [left, right] for row in outcomes)):
                raise ValueError(f'unexpected {model} outcomes with fence={fenced}')
            cases += 1
            schedules += report['schedules']
    return dict(cases=cases, schedules=schedules, status='passed')


if __name__ == '__main__':
    directory = Path(__file__).resolve().parent
    root = directory if (directory / 'examples').is_dir() else directory.parent
    print(json.dumps(campaign(root / 'examples')))
