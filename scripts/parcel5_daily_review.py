"""Render the final paired transcripts from saved evaluation artifacts. No inference."""
import json
from pathlib import Path

REPORT = Path(__file__).resolve().parents[1] / 'docs' / 'parcel-sft16-daily'
MODELS = {'stock': 'Corrected 3.3', 'coverage': 'Previous 109', 'split': 'Split 109'}


def render(results, references):
    runs = results['runs']
    lines = ['# Everyday conversations', '',
             'Each chat starts with a clean history. Identical responses are shown together. '
             'The database comparison appears when any numeric reply differs from the reference. '
             'The [frozen scoring rules](protocol.md) allow equivalent numeric formatting.', '']
    for c in results['cases']:
        key = c['id']
        labels = [f"{name} **{runs[m]['outcomes'][key]}**" for m, name in MODELS.items()]
        lines.extend([f"## {key} · {c['family'].replace('-', ' ')}", '', ' · '.join(labels), ''])
        for i, (q, step) in enumerate(zip(c['turns'], c['checks'], strict=True)):
            lines.extend([f"**{i + 1}.** {q}", ''])
            grouped = {}
            for m, name in MODELS.items():
                text = runs[m]['responses'][key][i]['answer']
                outcome = runs[m]['steps'][key][i]
                grouped.setdefault((text, outcome), []).append(name)
            if step['expected'] is None:
                field = step.get('missing')
                lines.extend([f'Expected a question about the {field}.' if field else
                              'The requested detail is unavailable.', ''])
            else:
                answer = references[f'{key}/{i + 1}']
                if any(text != answer for text, _ in grouped):
                    lines.extend(['**PostgreSQL reference**', '', '~~~text', answer, '~~~', ''])
            for (text, outcome), names in grouped.items():
                label = 'All three' if len(names) == len(MODELS) else ' and '.join(names)
                lines.extend([f'**{label}** · {outcome}', '', '~~~text', text, '~~~', ''])
    return '\n'.join(lines)


if __name__ == '__main__':
    results = json.loads((REPORT / 'results.json').read_text())
    reference = json.loads((REPORT / 'postgres.json').read_text())['answers']
    (REPORT / 'conversations.md').write_text(render(results, reference))
