"""Generate retrospective diagnostic tables and SVG from frozen audit inputs."""
import argparse
import csv
from fractions import Fraction as F
import json
from pathlib import Path
from analysis.frantz_fig4_audit import interpolation_envelope, _outward


def rows(path):
    with Path(path).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def report(mapping, locked, out):
    mapping, out = Path(mapping), Path(out)
    if out.exists():
        raise ValueError('output directory already exists')
    curves = rows(mapping / 'accepted.csv')
    markers = rows(mapping / 'mapped_markers.csv')
    forecast = json.loads(Path(locked).read_text())
    root = Path(__file__).resolve().parents[1]
    historical = rows(root/'data/frantz_fig4_calibration.csv') + rows(root/'data/frantz_fig4_heldout_24h.csv')
    comparisons = []
    for old in historical:
        age, time, value = (F(old[k]) for k in ('age_h','time_h','log_ratio'))
        pts=[]
        for m in markers:
            if age not in [F(a) for a in m['series'].split(';')]:
                continue
            pts.append({'id':m['id'], 'x':None if not m['x_low'] else (F(m['x_low']),F(m['x_high'])), 'y':None if not m['y_low'] else (F(m['y_low']),F(m['y_high'])), 'optional':len(m['series'].split(';'))>1})
        envelope = interpolation_envelope(pts,time-F('.05'),time+F('.05'))
        classification='unresolved_source'
        if envelope:
            classification = 'disjoint' if envelope[1]<value-F('.04') or envelope[0]>value+F('.04') else 'possible_overlap'
        direct = [p for p in pts if p['x'] is not None and p['x'][0] <= time+F('.05') and p['x'][1] >= time-F('.05')]
        direct_state = 'unresolved_source'
        if direct and all(p['y'] is not None for p in direct):
            direct_state = 'disjoint_marker_regions' if all(p['y'][1]<value-F('.04') or p['y'][0]>value+F('.04') for p in direct) else 'possible_marker_overlap'
        comparisons.append({'source_marker_ids':';'.join(p['id'] for p in direct),'source_marker_comparison':direct_state,'age_h':str(float(age)), 'time_h':str(float(time)), 'historical_log':str(float(value)), 'historical_time_low':str(float(time-F('.05'))), 'historical_time_high':str(float(time+F('.05'))), 'historical_log_low':str(float(value-F('.04'))), 'historical_log_high':str(float(value+F('.04'))), 'new_log_low_over_time_window':_outward(envelope[0]) if envelope else '', 'new_log_high_over_time_window':_outward(envelope[1],True) if envelope else '', 'comparison':classification})
    out.mkdir(parents=True)
    with (out/'historical-comparison.csv').open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(comparisons[0]),lineterminator='\n');w.writeheader();w.writerows(comparisons)
    svg=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="720" viewBox="0 0 1000 720"><rect width="1000" height="720" fill="white"/><style>text{font-family:sans-serif;font-size:13px}</style>']
    for n,age in enumerate((F('.5'),F(6),F(12),F(24))):
        ox=60+(n%2)*480;oy=50+(n//2)*330
        x=lambda t:ox+float(t)*110
        y=lambda v:oy-float(v)*175
        svg.append(f'<text x="{ox}" y="{oy-20}">{float(age):g} h preparation</text><path d="M {ox},{oy} V {oy+260} H {ox+370}" fill="none" stroke="black"/>')
        for c in curves:
            if F(c['age_h'])!=age:continue
            px=x(F(c['time_h']))
            if not c['log_low']:
                svg.append(f'<text x="{px-10}" y="{oy+245}" fill="#a00">NA</text>')
            else:
                lo,hi=y(F(c['log_low'])),y(F(c['log_high']))
                svg.append(f'<path d="M {px},{lo} V {hi} M {px-5},{lo} H {px+5} M {px-5},{hi} H {px+5}" stroke="#175bb0" stroke-width="3"/>')
        for o in historical:
            if F(o['age_h'])==age:
                svg.append(f'<circle cx="{x(F(o["time_h"]))}" cy="{y(F(o["log_ratio"]))}" r="4" fill="#777"/>')
        if age==24:
            for field,color in [('model_log','#c40'),('reference_12h_log','#087')]:
                points=' '.join(f'{x(F(str(p["time_h"])))},{y(F(str(p[field])))}' for p in forecast['predictions'])
                svg.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2"/>')
        for t in (0,1,2,3):svg.append(f'<text x="{x(t)-3}" y="{oy+278}">{t}</text>')
        svg.append(f'<text x="{ox}" y="{oy+300}">Time after exchange (h); vertical: plotted log units</text>')
        for v in (0,-.5,-1,-1.5):svg.append(f'<text x="{ox-38}" y="{y(v)+4}">{v:g}</text>')
    svg.append('<text x="60" y="705">Blue: reading bounds; gray: historical extraction; red: fixed model; green: fixed reference; NA: missing interval.</text></svg>')
    (out/'diagnostic.svg').write_text('\n'.join(svg)+'\n',encoding='utf-8',newline='\n')
    (out/'limits.md').write_text('''# Diagnostic limits

Retrospective source audit, not a new held-out prediction. Blue intervals describe raster reading uncertainty, not experimental variability or confidence intervals. Historical model and reference remain fixed. Missing source intervals stay missing.

The comparison encloses admissible new readings over each historical time window ±0.05 h, and compares against the old ordinate window ±0.04 plotted log units. `possible_overlap` means those conservative rectangles can overlap; it does not prove the old reading correct. `disjoint` excludes overlap under this calculation. `unresolved_source` cannot support either conclusion. Unknown log base is retained; no conversion to physical fraction is made.
''',encoding='utf-8',newline='\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--mapping',required=True);parser.add_argument('--locked',required=True);parser.add_argument('--out',required=True)
    a=parser.parse_args();report(a.mapping,a.locked,a.out)
