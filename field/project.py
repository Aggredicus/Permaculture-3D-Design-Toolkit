"""Single, versioned replay format for CLI, browser and hosted compute."""
import json
import sys
import numpy as np

from . import design as d
from .analysis import contours, drainage, slope, sunlight
from .grid import Grid, sample
from .export import geotiff, obj
from .cloud import las
from .report import plan_svg

MAX_BYTES = 512 * 1024
FORMATS = ('json', 'svg', 'las', 'obj', 'tif')


def number(x, low, high):
    if type(x) not in (float, int) or not low <= x <= high:
        raise ValueError('numeric value outside bounds')
    return float(x)


def check_keys(data, allowed):
    if type(data) is not dict or data.keys() - set(allowed.split()):
        raise ValueError('unexpected field')


def decode(raw):
    if len(raw) > MAX_BYTES:
        raise ValueError('project too large')
    data = json.loads(raw)
    check_keys(data, 'version title grid operations interval bearing altitude scale supply')
    if data.get('version') != 1 or not isinstance(data.get('title'), str) or not 1 <= len(data['title']) <= 80:
        raise ValueError('invalid project title or version')
    return data


def base(p):
    if 'grid' not in p:
        return sample()
    b = p['grid']
    check_keys(b, 'west north step epsg z')
    z = b['z']
    if not isinstance(z, list) or not 2 <= len(z) <= 160:
        raise ValueError('invalid rows')
    for row in z:
        if type(row) is not list or not 2 <= len(row) <= 160:
            raise ValueError('invalid columns')
        for v in row:
            number(v, -12000, 12000)
    epsg = b.get('epsg', 0)
    if type(epsg) is not int or not 0 <= epsg < 32767:
        raise ValueError('invalid EPSG')
    return Grid(z, number(b['step'], .05, 1000), number(b['west'], -1e8, 1e8),
                number(b['north'], -1e8, 1e8), epsg)


def replay(p):
    original = grid = base(p)
    operations = p.get('operations', [])
    if not isinstance(operations, list) or len(operations) > 150:
        raise ValueError('limit is 150 operations')
    objects, runs, plants = [], [], []
    supply = number(p.get('supply', 600), .1, 1e6)
    budget = 400
    for op in operations:
        check_keys(op, 'kind points name radius delta depth bank width number bearing spread spacing rate')
        kind, points = op['kind'], op['points']
        if type(points) is not list or not 1 <= len(points) <= 64:
            raise ValueError('invalid vertex count')
        budget -= len(points)
        if budget < 0:
            raise ValueError('project vertex limit')
        for pair in points:
            if type(pair) is not list or len(pair) != 2:
                raise ValueError('invalid point')
            number(pair[0], grid.west, grid.west+grid.step*(grid.z.shape[1]-1))
            number(pair[1], grid.north-grid.step*(grid.z.shape[0]-1), grid.north)
        one = points[0]
        info = dict(kind=kind, points=points)
        if kind == 'plant':
            a = d.plant(op['name'], one, plants, op.get('radius'))
            info.update(a)
            plants.append(a)
        elif kind == 'grade':
            grid = d.grade(grid, one, number(op['radius'], .1, 500), number(op['delta'], -10, 10))
        elif kind == 'swale':
            grid = d.swale(grid, points, number(op['width'], .1, 500), number(op['depth'], .01, 10),
                           number(op.get('bank', 0), 0, 10))
            info.update(d.measure(points))
        elif kind == 'zone':
            info.update(d.zone(points, int(number(op['number'], 0, 5))))
        elif kind == 'sector':
            info['points'] = d.sector(one, number(op['bearing'], 0, 360),
                                      number(op['spread'], 1, 360), number(op['radius'], .1, 500))
        elif kind == 'drip':
            a = d.irrigation(points, number(op['spacing'], .05, 100), number(op['rate'], .1, 5000), supply)
            runs.append(a)
            info.update(a)
        elif kind in ('distance', 'area'):
            info.update(d.zone(points, 0) if kind == 'area' else d.measure(points))
        else:
            raise ValueError('unknown operation')
        objects.append(info)
    q = d.schedule(plants, runs)
    q['over_capacity'] = q['demand_lph'] > supply
    return original, grid, objects, q


def run(raw, fmt='json'):
    p = decode(raw)
    original, g, objects, q = replay(p)
    interval = number(p.get('interval', 1), .05, 5000)
    if fmt == 'svg':
        return plan_svg(g, objects, q, number(p.get('scale', 500), 10, 100000), interval).encode()
    if fmt == 'obj':
        return ''.join(obj(g)).encode()
    if fmt == 'tif':
        return geotiff(g)
    if fmt == 'las':
        pts = np.column_stack([v.ravel() for v in (*g.xy(), g.z)])
        return las(pts, np.ones(len(pts), dtype=int))
    if fmt != 'json':
        raise ValueError('export format')
    area, basin, sinks = drainage(g)
    gradient, aspect = slope(g)
    light = sunlight(g, number(p.get('bearing', 225), 0, 360), number(p.get('altitude', 30), .1, 90))
    result = dict(grid=dict(west=g.west, north=g.north, step=g.step, epsg=g.epsg),
                  plants=d.PLANTS, objects=objects, schedule=q, volume=d.volumes(original, g),
                  contours=contours(g, interval, max_lines=30000), outlets=int(sinks.sum()))
    for name, array in dict(z=g.z, slope=gradient, aspect=np.nan_to_num(aspect, nan=-1),
                            flow=area, basin=basin, sun=light, change=g.z-original.z).items():
        result[name] = array.round(5).tolist()
    return json.dumps(result, allow_nan=False, separators=(',', ':')).encode()


if __name__ == '__main__':
    try:
        sys.stdout.buffer.write(run(sys.stdin.buffer.read(MAX_BYTES+1), *sys.argv[1:]))
    except (ValueError, KeyError, TypeError, OverflowError, RecursionError, IndexError):
        sys.exit('Invalid project, unavailable output or limits exceeded')
