"""Print at actual size. Drawing dimensions in metres, page units in millimetres."""
from html import escape
from .analysis import contours


def plan_svg(g, objects, quantities, scale=500, interval=1):
    if not 10 <= scale <= 100000:
        raise ValueError('bad scale')
    h, w = (g.z.shape[0]-1)*g.step, (g.z.shape[1]-1)*g.step
    k = 1000/scale
    if w*k > 267 or h*k > 146:
        raise ValueError('drawing exceeds A4 landscape, increase scale denominator')
    def pts(path):
        return ' '.join(f'{x-g.west:.4f},{g.north-y:.4f}' for x, y in path)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="297mm" height="210mm" viewBox="0 0 297 210">',
           '<rect width="297" height="210" fill="white"/>',
           f'<text x="15" y="12" font-size="5">Site plan · 1∶{scale} · contours {interval:g} m · north up</text>',
           f'<g transform="translate(15 20) scale({k})" fill="none" stroke-width="{.22/k}">',
           f'<rect width="{w}" height="{h}" stroke="#243d35"/>']
    for _, path in contours(g, interval):
        svg.append(f'<polyline stroke="#9e997c" points="{pts(path)}"/>')
    for o in objects:
        if o['kind'] == 'plant':
            x, y = o['points'][0]
            svg.append(f'<circle cx="{x-g.west}" cy="{g.north-y}" r="{o["radius"]}" fill="#87ac78" stroke="#345345"/>')
        else:
            tag = 'polygon' if o['kind'] in ('zone', 'sector') else 'polyline'
            color = '#28688a' if o['kind'] in ('drip', 'swale') else '#a95827'
            svg.append(f'<{tag} stroke="{color}" points="{pts(o["points"])}"/>')
    svg += ['</g>', '<path d="M15 176h50" stroke="black" stroke-width=".6"/>',
            f'<text x="15" y="182" font-size="3.5">50 mm check bar = {50/k:g} m • print at 100%</text>',
            f'<text x="15" y="190" font-size="3.5">Pipe {quantities["pipe_m"]:.2f} m · {quantities["emitters"]} emitters · {quantities["demand_lph"]:.1f} L/h</text>',
            '<text x="15" y="198" font-size="3.5">'+escape(' • '.join(f'{n} × {name}' for name,n in quantities['plants'].items()))+'</text></svg>']
    return ''.join(svg)
