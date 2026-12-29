"""Render standalone SVG diagnostics directly from the sealed measurements."""
from parcel6_train import REPORT, ev

COLORS = ['#006b70', '#ba4519']


def render():
    runs = ev.read(REPORT/'training.json')['runs']
    stats = ev.read(REPORT/'diagnostics.json')
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1060 835" width="1060" height="835" '
           'role="img" aria-label="Phase 6 training and fixed-input loss diagnostics">',
           '<rect width="1060" height="835" fill="#fbfbf8"/>',
           '<style>text{font-family:Helvetica,Arial,sans-serif;font-variant-numeric:tabular-nums}'
           '.hover{opacity:0}.hover:hover{opacity:1}</style>']

    def text(x, y, value, size=14, weight=400, color='#415565', align='start'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
                   f'text-anchor="{align}" font-weight="{weight}">{value}</text>')

    def line(x, y, end, bottom, color='#dfe6e7', w=1):
        svg.append(f'<line x1="{x}" y1="{y}" x2="{end}" y2="{bottom}" stroke="{color}" stroke-width="{w}"/>')

    def chart(left, top, width, height, ticks, series, labels, dots=False, thin=False):
        def y(v):
            return top + height - (v-ticks[0]) * height / (ticks[-1]-ticks[0])
        def x(index):
            return left + width*index/(len(series[0])-1)
        for v in ticks:
            line(left, y(v), left+width, y(v))
            text(left-10, y(v)+5, f'{v:g}', 13, align='end')
        for i, title in labels:
            text(x(i), top+height+21, title, 13, align='middle')
        for values, color in zip(series, COLORS):
            pts = ' '.join(f'{x(i):.1f},{y(v):.1f}' for i, v in enumerate(values))
            weight = 1.7 if thin else 3
            svg.append(f'<polyline points="{pts}" stroke="{color}" fill="none" stroke-width="{weight}" '
                       'stroke-linejoin="round" stroke-linecap="round"/>')
            for i, v in enumerate(values):
                radius = 4 if dots else 5
                css = '' if dots else ' class="hover"'
                svg.append(f'<circle{css} cx="{x(i)}" cy="{y(v)}" r="{radius}" fill="{color}">'
                           f'<title>{i+1} · {v:.4f}</title></circle>')

    text(42, 38, 'PARCEL   /   PHASE 6     •     FROZEN 109', 13, 700, COLORS[0])
    text(42, 81, 'Lower preference loss came with more false refusals', 32, 700, '#122c39')
    for i, name in enumerate(('DPO', 'SimPO')):
        x = 793 + 112*i
        line(x, 33, x+25, 33, COLORS[i], 4)
        text(x+34, 38, name, 15, 600, COLORS[i])
    text(42, 123, 'Loss by training batch', 19, 700, '#122c39')
    text(42, 148, 'The two methods saw the same pairs in the same order. Both peaked on batch 72.', 15)
    arms = ['dpo', 'simpo']
    raw = [[s['loss'] for s in runs[m]['steps']] for m in arms]
    chart(84, 177, 918, 170, [0, 0.5, 1, 1.5, 2], raw,
          [(i-1,i) for i in (1,10,20,30,40,50,60,72,80,87)], thin=True)
    text(42, 408, 'What changed between 109 and the saved adapters?', 20, 700, '#122c39')
    text(42, 434, 'Each point blends the same fraction of the final adapter into 109. These are diagnostic weights.', 15)
    ticks = list(enumerate(['109', '25%', '50%', '75%', '100%']))
    plots = [('train_loss', 'Preference loss  ·  24 fixed training pairs', [0.3,0.4,0.5,0.6,0.7,0.8]),
             ('accuracy', 'Correct coverage decisions  ·  100 calls', [60,70,80,90,100])]
    for i, (key, title, scale) in enumerate(plots):
        x = 84+500*i
        text(x-40, 478, title, 17, 600, '#122c39')
        data = [[v[key]*(100 if key == 'accuracy' else 1) for v in stats['arms'][m]['points']] for m in arms]
        chart(x, 503, 411, 161, scale, data, ticks, dots=True)
    line(42, 719, 1018, 719)
    text(42, 750, 'Fresh conversations passed', 16, 700, '#122c39')
    results = ev.read(REPORT/'fresh.json')['runs']
    for i, (m, name) in enumerate([('previous','Previous 109'), ('dpo','DPO'), ('simpo','SimPO')]):
        r = results[m]['current']
        text(335+222*i, 750, f"{name}   {r['passed']}/{sum(r.values())}", 16, 700,
             '#122c39' if i == 0 else COLORS[i-1])
    text(42, 784, 'The two objectives use different scales. Compare changes within each method. Coverage is one model decision.', 14)
    text(42, 806, 'The diagnostic matched 100/100 live decisions for 109 and 99/100 for each candidate. Full conversations use live results.', 14)
    return '\n'.join(svg+['</svg>', ''])


if __name__ == '__main__':
    (REPORT/'loss.svg').write_text(render())
