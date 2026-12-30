"""Read falling-note bars and constrain their performance times."""
import collections
from bisect import bisect_left, bisect_right
from dataclasses import replace
from functools import lru_cache

import numpy as np

from ..generator.video import CURRENT_LAYOUT, DEFAULT_STYLE, LEGACY_LAYOUT, build_keyboard
from .media import iter_frames

STYLE = DEFAULT_STYLE
W, H, FPS = STYLE.width, STYLE.height, STYLE.fps
GEO = STYLE.geometry
KEYS = sorted(GEO)
CX = {m: (GEO[m][0] + GEO[m][1]) // 2 for m in KEYS}
COLS = np.array([CX[m] + d for m in KEYS for d in (-1, 0, 1)])
LUMA = np.array([0.299, 0.587, 0.114], np.float32)

RH, LH = np.array(STYLE.rh), np.array(STYLE.lh)
NOTE_COL = {(False, 'R'): RH, (False, 'L'): LH,
            (True, 'R'): (RH * 0.72).astype(np.uint8).astype(int),
            (True, 'L'): (LH * 0.72).astype(np.uint8).astype(int)}
# luma thresholds bg/border/interior per key family (white, black)
# 42 stays above the encoded title gray and below the dark border rows of the bars
THR = {False: (45.0, 110.0), True: (42.0, 78.0)}


def frame_time(fi):
    return fi / FPS


# ---------------------------------------------------------------- glyph templates
def _glyph_box(cx, cy, glyph):
    gh, gw = glyph.shape
    return int(cx - gw / 2), int(cy - gh / 2)


def _note_templates():
    out = {}
    for blk in (False, True):
        for hand in 'RL':
            col = NOTE_COL[(blk, hand)].astype(np.float64)
            out[(blk, hand)] = {f: col * (1 - (g / 255.0)[..., None]) + 255.0 * (g / 255.0)[..., None]
                                for f, g in STYLE.glyphs.items()}
    return out


NOTE_TPL = _note_templates()
NOTE_MASK = np.zeros(STYLE.glyphs[1].shape, bool)
for g in STYLE.glyphs.values():
    NOTE_MASK |= g > 0


@lru_cache(maxsize=2)
def key_templates(layout):
    """Crop of build_keyboard({m: (hand, f)}) around each key's digit box."""
    out = {}
    for m in KEYS:
        x0, x1, blk = GEO[m]
        cy = layout.key_row(STYLE, blk)
        bx, by = _glyph_box((x0 + x1) / 2, cy, STYLE.glyphs[1])
        gh, gw = STYLE.glyphs[1].shape
        for hand in 'RL':
            for f in range(1, 6):
                kb = build_keyboard({m: (hand, f)}, layout=layout)
                out[(m, hand, f)] = kb[by:by + gh, bx:bx + gw].astype(np.float64)
        out[m] = (bx, by, gw, gh)
    return out


# ---------------------------------------------------------------- per-frame extraction
def classify_column(geometry, lum, blk):
    """Classify the median luma at a key centre as background, edge, interior or hit line."""
    lo, hi = THR[blk]
    cls = np.where(lum < lo, 'B', np.where(lum < hi, 'E', 'I'))
    cls[geometry.hit_top:] = 'H'
    return cls


def parse_runs(geometry, cls, glyph=None, *, digit_at_top=False):
    """Split a classified column into bar pieces.

    Each piece: dict(top=row, top_kind, bot=row of bottom border, bot_kind, rows=(a, b)).
    top_kind: 'edge' (border row is the bar's own top), 'clip' (run starts at row 0),
              'hidden' (covered by a later bar on the same key).
    bot_kind: 'edge' (exact bottom border, yb = bot + 1), 'hit' (bar runs into the hit line),
              'unknown'.
    """
    pieces = []
    n = geometry.hit_top
    i = 0
    while i < n:
        if cls[i] == 'B':
            i += 1
            continue
        s = i
        while i < n and cls[i] != 'B':
            i += 1
        e = i - 1                       # run s..e
        if s == 0:
            cur = dict(a=0, top=0, top_kind='clip')
            j = 1
        elif cls[s] == 'E':
            cur = dict(a=s, top=s, top_kind='edge')
            j = s + 1
        else:
            cur = dict(a=s, top=s, top_kind='unknown')
            j = s + 1
        while j <= e:
            if cls[j] == 'E' and j < e:
                if cls[j + 1] != 'E' and glyph is not None:
                    # single border row between interiors: bottom of the bar above, or top of a
                    # later bar painted inside a longer earlier bar
                    h = j + 1 - cur['top']
                    g = glyph(cur['a'], j) if digit_at_top or h >= 26 else 'n/a'
                    if digit_at_top:
                        cur['ambig'] = j
                        cur['probe'] = {'yes': 'bottom', 'no': 'top'}.get(g)
                    elif g == 'no':
                        cur.update(b=j - 1, bot=None, bot_kind='under')
                        pieces.append(cur)
                        cur = dict(a=j, top=j, top_kind='edge', decided=('top', j))
                        j += 1
                        continue
                    elif g == 'n/a':
                        cur['ambig'] = j
                    else:
                        cur['decided'] = ('bottom', j)
                cur.update(b=j, bot=j, bot_kind='edge')
                pieces.append(cur)
                upper = cur
                if cls[j + 1] == 'E':
                    cur = dict(a=j + 1, top=j + 1, top_kind='edge')
                    j += 2
                else:
                    cur = dict(a=j + 1, top=j + 1, top_kind='hidden')
                    j += 1
                if 'ambig' in upper:
                    upper['lower'] = cur
                continue
            j += 1
        # run end
        if e == n - 1:
            if cls[e] == 'E' and cur['a'] == e:
                cur.update(b=e, bot=None, bot_kind='hit', residual=True)
            else:
                cur.update(b=e, bot=None, bot_kind='hit')
        elif cls[e] == 'E' and cur['a'] < e:
            cur.update(b=e, bot=e, bot_kind='edge')
        else:
            cur.update(b=e, bot=None, bot_kind='unknown')
        if cur['a'] <= cur['b']:
            pieces.append(cur)
    return pieces


def piece_hand(rgb_col, piece, blk):
    a, b = piece['a'], piece['b']
    if b - a < 2:
        # only border rows: compare with the darker border colours
        c = np.median(rgb_col[a:b + 1], axis=0)
        dists = {h: float(np.abs(c - (NOTE_COL[(blk, h)] * 0.5).astype(int)).sum()) for h in 'RL'}
        h = min(dists, key=dists.get)
        return h, dists[h]
    seg = rgb_col[a + 1:b]
    lum = seg @ LUMA
    base = np.median(lum)
    seg = seg[lum < base + 25]          # drop glyph pixels
    if len(seg) == 0:
        return None, 1e9
    c = np.median(seg, axis=0)
    dists = {h: float(np.abs(c - NOTE_COL[(blk, h)]).sum()) for h in 'RL'}
    h = min(dists, key=dists.get)
    return h, dists[h]


def note_finger(geometry, frame, m, cy, hand):
    """Best digit for a bar glyph centered at cy; returns (finger, margin)."""
    x0, x1, blk = GEO[m]
    gx, gy = _glyph_box((x0 + x1) / 2, cy, STYLE.glyphs[1])
    gh, gw = STYLE.glyphs[1].shape
    if gx < 0 or gy < 0 or gx + gw > W or gy + gh > geometry.hit_top:
        return None, 0.0
    crop = frame[gy:gy + gh, gx:gx + gw].astype(np.float64)
    mask = NOTE_MASK.copy()
    # bar columns only (black-key glyphs are wider than the bar)
    cols = np.arange(gx, gx + gw)
    mask &= ((cols >= x0 + 2) & (cols < x1 - 2))[None, :]
    errs = {f: float((((crop - t) ** 2).sum(2))[mask].mean()) for f, t in NOTE_TPL[(blk, hand)].items()}
    errs[0] = float((((crop - NOTE_COL[(blk, hand)]) ** 2).sum(2))[mask].mean())
    order = sorted(errs, key=errs.get)
    if order[0] == 0:
        return None, 0.0
    return order[0], errs[order[1]] - errs[order[0]]


def glyph_test(geometry, frame, m, cy, hand, *, aligned=False):
    """'yes' if a digit glyph is centered at cy, 'no' if the bar is plain there, 'n/a' if unclear."""
    x0, x1, blk = GEO[m]
    gx, gy = _glyph_box((x0 + x1) / 2, cy, STYLE.glyphs[1])
    gh, gw = STYLE.glyphs[1].shape
    if hand is None or gx < 0 or gy < 0 or gx + gw > W or gy + gh > geometry.hit_top:
        return 'n/a'
    crop = frame[gy:gy + gh, gx:gx + gw].astype(np.float64)
    cols = np.arange(gx, gx + gw)
    mask = NOTE_MASK & ((cols >= x0 + 2) & (cols < x1 - 2))[None, :]
    plain = float((((crop - NOTE_COL[(blk, hand)]) ** 2).sum(2))[mask].mean())
    best = min(float((((crop - t) ** 2).sum(2))[mask].mean()) for t in NOTE_TPL[(blk, hand)].values())
    if best < 0.5 * plain and plain - best > 300:
        if aligned:
            # A nearby digit can match a shifted template without belonging
            # to this border. Its own center must fit better.
            for delta in (-4, -3, -2, -1, 1, 2, 3, 4):
                row = gy + delta
                if 0 <= row and row + gh <= geometry.hit_top:
                    shifted = frame[row:row + gh, gx:gx + gw].astype(np.float64)
                    if any(float((((shifted - t) ** 2).sum(2))[mask].mean()) < best
                           for t in NOTE_TPL[(blk, hand)].values()):
                        return 'n/a'
        return 'yes'
    if plain <= best * 1.5 or plain < 300:
        return 'no'
    return 'n/a'


def glyph_bottom(geometry, frame, m, top, hand):
    """Infer a foot hidden in the hit line from the legacy digit position."""
    fall = geometry.fall_height
    x0, x1, blk = GEO[m]
    gh, gw = STYLE.glyphs[1].shape
    res = []
    for yb in (fall - 2, fall - 1, fall):
        if yb - top < 26:
            continue
        gx, gy = _glyph_box((x0 + x1) / 2, LEGACY_LAYOUT.bar_row(top, yb), STYLE.glyphs[1])
        crop = frame[gy:gy + gh, gx:gx + gw].astype(np.float64)
        cols = np.arange(gx, gx + gw)
        mask = NOTE_MASK & ((cols >= x0 + 2) & (cols < x1 - 2))[None, :]
        for f, t in NOTE_TPL[(blk, hand)].items():
            res.append((float((((crop - t) ** 2).sum(2))[mask].mean()), yb, f))
    if len(res) < 2:
        return None
    res.sort()
    best = res[0]
    alt = min(r[0] for r in res if r[1] != best[1]) if any(r[1] != best[1] for r in res) else None
    if alt is None or alt - best[0] < 200 or best[0] > 1500:
        return None
    return best[1], best[2]


def keyboard_state(geometry, frame, layout):
    """{m: (hand, finger, margin)} for pressed keys."""
    frame = frame[geometry.fall_height:]
    tpl = key_templates(layout)
    out = {}
    unp_w = np.array([245, 245, 245]); unp_b = np.array([25, 25, 28])
    for m in KEYS:
        x0, x1, blk = GEO[m]
        if blk:
            patch = frame[10:40, x0 + 3:x1 - 3]
            cands = {'U': unp_b, 'R': np.rint(RH * 0.72), 'L': np.rint(LH * 0.72)}
        else:
            patch = frame[100:108, x0 + 4:x1 - 4]
            cands = {'U': unp_w, 'R': RH, 'L': LH}
        c = np.median(patch.reshape(-1, 3), axis=0)
        st = min(cands, key=lambda k: np.abs(c - cands[k]).sum())
        if st == 'U':
            continue
        bx, by, gw, gh = tpl[m]
        crop = frame[by:by + gh, bx:bx + gw].astype(np.float64)
        errs = {f: float(((crop - tpl[(m, st, f)]) ** 2).mean()) for f in range(1, 6)}
        order = sorted(errs, key=errs.get)
        out[m] = (st, order[0], errs[order[1]] - errs[order[0]])
    return out


def extract(geometry, frame, fi, layout):
    """All observations of one decoded RGB frame."""
    fall = geometry.fall_height
    strip = frame[:fall, COLS].astype(np.float32)
    lum = strip @ LUMA
    obs = []
    for k, m in enumerate(KEYS):
        blk = GEO[m][2]
        col_l = np.median(lum[:, 3 * k:3 * k + 3], axis=1)
        if CX[m] < 150:
            col_l[:80] = 0          # counter and legend text
        cls = classify_column(geometry, col_l, blk)
        if not (cls == 'E').any() and not (cls == 'I').any():
            continue
        rgb_col = strip[:, 3 * k + 1]

        def gfn(a, j):
            if layout.bar_top:
                # A digit below a single border supports a later bar's top.
                stop = j + 1
                while stop < geometry.hit_top and cls[stop] == 'I':
                    stop += 1
                if stop - j < 26:
                    return 'n/a'
                hand, _ = piece_hand(rgb_col, dict(a=j, b=stop - 1), blk)
                evidence = glyph_test(geometry, frame, m, layout.bar_row(j, stop), hand, aligned=True)
                return {'yes': 'no', 'no': 'yes', 'n/a': 'n/a'}[evidence]
            hand, _ = piece_hand(rgb_col, dict(a=a, b=j), blk)
            return glyph_test(geometry, frame, m, layout.bar_row(a, j + 1), hand)
        for pc in parse_runs(geometry, cls, gfn, digit_at_top=layout.bar_top):
            hand, hd = piece_hand(rgb_col, pc, blk)
            pc.update(fi=fi, m=m, hand=hand, hand_dist=hd)
            if layout.bar_top and pc['bot_kind'] == 'hit' and not pc.get('residual'):
                pc['foot_hidden'] = True
            if not layout.bar_top and pc['bot_kind'] == 'hit' and pc['top_kind'] in ('edge', 'clip') and hand and not pc.get('residual'):
                gb = glyph_bottom(geometry, frame, m, pc['top'], hand)
                if gb:
                    pc['glyph_yb'], pc['glyph_f'] = gb
            if pc['bot_kind'] == 'edge' and pc['top_kind'] in ('edge', 'clip') and hand:
                yb = pc['bot'] + 1
                if yb - pc['top'] >= 26:
                    pc['finger'], pc['finger_margin'] = note_finger(
                        geometry, frame, m, layout.bar_row(pc['top'], yb), hand)
            obs.append(pc)
    return obs, keyboard_state(geometry, frame, layout)


def read_frames(geometry, frames_iter, layout):
    pieces, keyb = [], {}
    for fi, fr in frames_iter:
        obs, kb = extract(geometry, fr, fi, layout)
        pieces.extend(obs)
        keyb[fi] = kb
    return pieces, keyb


# ---------------------------------------------------------------- exact predicates
def v_of(geometry, t, now):
    return geometry.fall_height * (1 - (t - now) / geometry.lookahead)


def yb_of(geometry, t0, now):
    return int(min(geometry.fall_height, v_of(geometry, t0, now)))


def yt_of(geometry, e, now):
    return int(max(0, v_of(geometry, e, now)))


def approx_onset(geometry, fi, yb):
    return edge_time(geometry, fi, yb + 0.5), edge_time(geometry, fi, yb - 0.5)


# ---------------------------------------------------------------- note building
def edge_time(geometry, fi, j):
    return frame_time(fi) + geometry.lookahead * (1 - (j + 0.5) / geometry.fall_height)


def resolve_polarity(geometry, pieces, tol=0.004):
    """Decide ambiguous single border rows by the decisions taken for the same edge in other frames."""
    dec = collections.defaultdict(list)
    for pc in pieces:
        if 'decided' in pc:
            kind, j = pc['decided']
            dec[pc['m']].append((edge_time(geometry, pc['fi'], j), kind))
    for v in dec.values():
        v.sort()
    stats = collections.Counter()
    for pc in pieces:
        if 'ambig' not in pc:
            continue
        j = pc['ambig']
        tau = edge_time(geometry, pc['fi'], j)
        near = [k for t, k in dec.get(pc['m'], []) if abs(t - tau) < tol]
        c = collections.Counter(near)
        if c and c['top'] > c['bottom']:
            pc.update(b=j - 1, bot=None, bot_kind='under')
            low = pc.get('lower')
            if low is not None:
                low.update(a=j, top=j, top_kind='edge')
            del pc['ambig']
            stats['to_top'] += 1
        elif c:
            del pc['ambig']
            stats['to_bottom'] += 1
        else:
            stats['unresolved'] += 1
            if pc.get('lower') is not None:
                pc['lower']['ambig_low'] = True
    return stats


def resolve_top_layout(geometry, pieces, keyb, tol=0.004):
    """Resolve moving single borders before allowing them to seed attacks."""
    edges = collections.defaultdict(list)
    transitions = collections.defaultdict(list)
    probes = collections.defaultdict(list)
    for pc in pieces:
        m, fi = pc['m'], pc['fi']
        if pc['top_kind'] == 'edge':
            edges[m].append((edge_time(geometry, fi, pc['top']), 'top'))
        if 'ambig' in pc:
            if pc['probe']:
                probes[m].append((edge_time(geometry, fi, pc['ambig']), pc['probe']))
        elif pc['bot_kind'] == 'edge':
            edges[m].append((edge_time(geometry, fi, pc['bot']), 'bottom'))
    seen = collections.defaultdict(set)
    previous = {}
    for fi, keys in sorted(keyb.items()):
        for m in previous.keys() | keys.keys():
            old, new = previous.get(m), keys.get(m)
            if (old and old[2] <= 200) or (new and new[2] <= 200):
                continue
            a, b = old[:2] if old else None, new[:2] if new else None
            if a != b:
                if b is None or b in seen[m]:
                    transitions[m].append((frame_time(fi), 'top'))
                else:
                    transitions[m].append((frame_time(fi), 'bottom'))
                if b is None:
                    seen[m].clear()
                else:
                    seen[m].add(b)
        previous = keys

    for tracks in (edges, probes, transitions):
        for observations in tracks.values():
            observations.sort()

    def nearby(observations, lower, upper):
        first = bisect_left(observations, (lower, ''))
        last = bisect_right(observations, (upper, 'top'))
        return (kind for _, kind in observations[first:last])

    for pc in pieces:
        if 'ambig' not in pc:
            continue
        m, fi, j = pc['m'], pc['fi'], pc['ambig']
        tau = edge_time(geometry, fi, j)
        clean = set(nearby(edges[m], tau - tol, tau + tol))
        # A foot's painted border is one row above its integer bottom.
        key = {kind for kind, row in (('top', j), ('bottom', j + 1))
               if kind in nearby(transitions[m], edge_time(geometry, fi, row) - tol,
                                 edge_time(geometry, fi, row) + 1 / FPS + tol)}
        votes = collections.Counter(nearby(probes[m], tau - tol, tau + tol))
        # A key can switch to an already sounding note whose first press
        # was obscured. Repeated aligned digits identify the covering top.
        if votes['top'] >= 2 and votes['top'] > votes['bottom']:
            decision = 'top'
        elif len(clean) == 1:
            decision, = clean
        elif len(key) == 1:
            decision, = key
        elif votes['top'] > votes['bottom']:
            decision = 'top'
        else:
            decision = None
        low = pc.get('lower')
        if decision == 'top':
            pc.update(b=j - 1, bot=None, bot_kind='under')
            if low is not None:
                low.update(a=j, top=j, top_kind='edge')
        elif decision is None:
            pc.update(bot=None, bot_kind='under')
            if low is not None:
                low['ambig_low'] = True
            continue
        del pc['ambig']


def build_notes(pieces, keyb, tol=0.012, *, layout=LEGACY_LAYOUT, geometry=STYLE):
    fall = geometry.fall_height
    last_bar_row = geometry.hit_top - 1
    if layout.bar_top:
        resolve_top_layout(geometry, pieces, keyb)
    else:
        resolve_polarity(geometry, pieces)
    by_m = collections.defaultdict(list)
    for pc in pieces:
        by_m[pc['m']].append(pc)
    notes = []
    for m, pcs in sorted(by_m.items()):
        # onset estimates from exact bottoms
        bots = [pc for pc in pcs if pc['bot_kind'] == 'edge' and pc['bot'] + 1 <= last_bar_row]
        est = sorted(((sum(approx_onset(geometry, pc['fi'], pc['bot'] + 1)) / 2, pc)
                      for pc in bots), key=lambda x: x[0])
        clusters = []
        for t, pc in est:
            if clusters and t - clusters[-1]['t_est'][-1] < tol:
                clusters[-1]['t_est'].append(t)
                clusters[-1]['pcs'].append(pc)
            else:
                clusters.append(dict(t_est=[t], pcs=[pc]))
        for c in clusters:
            notes.append(dict(p=m, pcs=c['pcs'], t_est=float(np.median(c['t_est']))))
    # attach top-edge pieces without a visible bottom (bottom in the hit line) by end estimate
    by_note_m = collections.defaultdict(list)
    for n in notes:
        by_note_m[n['p']].append(n)
    for n in notes:
        ends = []
        for pc in n['pcs']:
            if pc['top_kind'] == 'edge':
                ends.append(edge_time(geometry, pc['fi'], pc['top']))
        n['e_est'] = float(np.median(ends)) if ends else None
        n['extra'] = []
        hv = collections.Counter(pc['hand'] for pc in n['pcs'] if pc['hand'])
        n['hand'] = hv.most_common(1)[0][0] if hv else None
    for m, pcs in by_m.items():
        for pc in pcs:
            if pc['bot_kind'] != 'edge' or pc['bot'] + 1 > last_bar_row:
                if pc['top_kind'] != 'edge':
                    continue
                e = edge_time(geometry, pc['fi'], pc['top'])
                # the note's bottom lies below the piece: onset no later than the piece's lowest row
                t_max = edge_time(geometry, pc['fi'], pc['b']) + 0.01
                same = [n for n in by_note_m.get(m, []) if n['hand'] == pc['hand'] and n['t_est'] <= t_max]
                cands = [n for n in same if n['e_est'] is not None and abs(n['e_est'] - e) < tol]
                if not cands:
                    cands = [n for n in same if n['e_est'] is None and n['t_est'] < e]
                    cands = cands[-1:] if cands else []
                if len(cands) == 1:
                    cands[0]['extra'].append(pc)
    above_hit = collections.defaultdict(list)
    for pc in pieces:
        if pc['b'] == last_bar_row:
            above_hit[(pc['fi'], pc['m'])].append(pc)
    for n in notes:
        n['glyph_bots'] = []
    for pc in pieces:
        if 'glyph_yb' in pc:
            t = edge_time(geometry, pc['fi'], pc['glyph_yb'] - 1)
            if pc['glyph_yb'] == fall:
                t = frame_time(pc['fi'])
            c = [n for n in by_note_m.get(pc['m'], []) if n['hand'] == pc['hand'] and
                 (abs(n['t_est'] - t) < tol or (pc['glyph_yb'] == fall and t - 0.06 < n['t_est'] <= t + tol))]
            if len(c) == 1:
                c[0]['glyph_bots'].append(pc)
    # pieces with a covered top and a bottom in the hit line: the sounding note on that key
    for n in notes:
        n['hidden_hit'] = []
    for pc in pieces:
        if pc['top_kind'] == 'hidden' and pc['bot_kind'] == 'hit' and not pc.get('ambig_low') and pc['a'] - 1 < geometry.hit_top - 3:
            now = frame_time(pc['fi'])
            tau = edge_time(geometry, pc['fi'], pc['a'])
            c = [n for n in by_note_m.get(pc['m'], []) if n['hand'] == pc['hand'] and n['t_est'] <= now + 0.02
                 and (n['e_est'] is None or n['e_est'] >= tau - 0.01)]
            if c:
                c[-1]['hidden_hit'].append(pc)
    for n in notes:
        finish_note(geometry, n, keyb, by_note_m[n['p']] if layout.bar_top else ())
    def corroborated(note, onset):
        frames = {pc['fi'] for pc in note['pcs'] if onset is not None
                  and yb_of(geometry, onset, frame_time(pc['fi'])) == pc['bot'] + 1}
        if len(frames) >= 2:
            return True
        # A lone moving edge needs an independent press.
        fi = int(np.ceil(note['t_est'] * FPS))
        pressed = keyb.get(fi, {}).get(note['p'])
        return (pressed is not None and pressed[0] == note['hand'] and pressed[2] > 200
                and not any(other is not note and other['t_est'] <= fi / FPS + tol
                            and (other['e_est'] is None or other['e_est'] >= fi / FPS - tol)
                            for other in by_note_m[note['p']]))

    if geometry.fall_height > STYLE.fall_height:
        candidates = collections.defaultdict(list)
        for n in notes:
            fallback = n['onset_touch'][1][0] if 'onset_touch' in n else None
            if corroborated(n, n['t_lo']) or (fallback and corroborated(n, fallback[0])):
                candidates[n['p']].append(n.copy())
        for n in notes:
            resolve_onset_touch(n, candidates[n['p']])

    notes = [n for n in notes if n.get('unresolved_touch') or corroborated(n, n['t_lo'])]
    for n in notes:
        if n['onset_obs'] - n['onset_outliers'] < 20:
            n['flags'].append('limited_onset_evidence')
        refine_frames(n, notes, keyb, above_hit)
        if n['onset_outliers'] > n['onset_obs'] * 0.15 and 'onset_conflict' not in n['flags']:
            n['flags'].append('onset_conflict')
        if n['end_outliers'] > n['end_obs'] * 0.15:
            n['flags'].append('end_conflict')
        if 'hand_conflict' in n['flags']:
            n['f'] = None
    notes.sort(key=lambda n: (n['t_lo'] if n['t_lo'] is not None else n['t_est'], n['p']))
    return notes


def _snap(pred, x, up):
    """Move x to the extreme double (up: largest, else smallest) where pred holds, near x."""
    step = np.inf if up else -np.inf
    back = -step
    if pred(x):
        for _ in range(4096):
            y = float(np.nextafter(x, step))
            if not pred(y):
                return x
            x = y
        return x
    for _ in range(4096):
        x = float(np.nextafter(x, back))
        if pred(x):
            return x
    return None


def exact_intervals(geometry, obs, kind):
    """kind 'onset': obs (fi, yb) with int(min(fall, v(t0))) == yb.
    kind 'end': obs (fi, yt) with int(max(0, v(e))) == yt; kind 'end_lb': v(e) >= yt."""
    fall = geometry.fall_height
    out = []
    for fi, y in obs:
        now = frame_time(fi)
        if kind != 'end_hidden_top':
            lo, hi = approx_onset(geometry, fi, y)
        if kind == 'onset':
            pred = (lambda t, now=now, y=y: yb_of(geometry, t, now) == y)
        elif kind == 'end':
            pred = (lambda t, now=now, y=y: yt_of(geometry, t, now) == y)
        elif kind == 'end_clip':
            # A clipped top gives only the lower bound on the end time.
            pred = lambda e, now=now: yt_of(geometry, e, now) == 0
            lower = _snap(pred, lo, False)
            if lower is not None:
                out.append((lower, 1e9))
            continue
        elif kind == 'end_hidden_top':
            # y = (a, yb): the bar's drawn top lies above row a (covered by a later bar)
            a, yb = y

            def pred(e, now=now, a=a, yb=yb):
                yt = yt_of(geometry, e, now)
                if yb - yt < 4:
                    yt = yb - 4
                return max(0, yt) <= a - 1
            lo = edge_time(geometry, fi, a - 0.5)
            l = _snap(pred, lo, False)
            if l is not None:
                out.append((l, 1e9))
            continue
        else:
            pred = (lambda t, now=now, y=y: v_of(geometry, t, now) >= y)
            lo = -1e9
        if kind == 'onset' and y == fall:
            lo = -1e9
        h = _snap(pred, hi, True)
        l = lo if lo == -1e9 else _snap(pred, lo, False)
        if h is None or l is None:
            continue
        out.append((l, h))
    return out


def robust_intersection(ivals):
    """Closed intervals of doubles; keep those covering the most-covered point."""
    if not ivals:
        return None, 0
    ev = sorted([(a, 0) for a, b in ivals] + [(b, 1) for a, b in ivals])
    best, cur, bx = -1, 0, None
    for x, k in ev:
        if k == 0:
            cur += 1
            if cur > best:
                best, bx = cur, x
        else:
            cur -= 1
    kept = [(a, b) for a, b in ivals if a <= bx <= b]
    lo = max(a for a, b in kept)
    hi = min(b for a, b in kept)
    return (lo, hi), len(ivals) - len(kept)


def positive_width_intersection(ivals):
    """Keep the constraints covering the best-supported span of positive width."""
    changes = collections.Counter()
    for lo, hi in ivals:
        if lo < hi:
            changes[lo] += 1
            changes[hi] -= 1
    best = count = 0
    span = None
    points = sorted(changes)
    for lo, hi in zip(points, points[1:]):
        count += changes[lo]
        if count > best:
            best, span = count, (lo, hi)
    if span is None:
        return None, len(ivals)
    kept = [(a, b) for a, b in ivals if a <= span[0] and span[1] <= b]
    return (max(a for a, _ in kept), min(b for _, b in kept)), len(ivals) - len(kept)


def finish_note(geometry, n, keyb, competing=()):
    fall = geometry.fall_height
    flags = []
    m = n['p']
    obs = [(pc['fi'], pc['bot'] + 1) for pc in n['pcs']] + [(pc['fi'], pc['glyph_yb']) for pc in n.get('glyph_bots', [])]
    pixel_onsets = exact_intervals(geometry, obs, 'onset')
    onset_constraints = list(pixel_onsets)
    taller = geometry.fall_height > STYLE.fall_height
    earliest_foot = geometry.hit_top if taller else fall - 2
    # This piece already reaches the strike line. If its key is still up,
    # the foot can end at the strike line with its border on the row above it.
    onset_constraints += [(approx_onset(geometry, pc['fi'], fall - 1)[0],
                           approx_onset(geometry, pc['fi'], earliest_foot)[1])
                          for pc in n['extra'] if pc.get('foot_hidden')
                          and pc['fi'] in keyb and m not in keyb[pc['fi']]]
    iv, out = robust_intersection(onset_constraints)
    n['onset_obs'], n['onset_outliers'] = len(obs), out
    if iv is None:
        flags.append('onset_conflict')
        n['t_lo'] = n['t_hi'] = None
    else:
        n['t_lo'], n['t_hi'] = iv
    eobs, elb = [], []
    for pc in n['pcs'] + n['extra']:
        if pc['top_kind'] != 'edge' or pc['top'] == 0:
            continue
        yt = pc['top']
        if pc['bot_kind'] == 'edge':
            yb = pc['bot'] + 1
            if yb - yt > 4:
                eobs.append((pc['fi'], yt))
            else:
                elb.append((pc['fi'], yt))
        elif pc['bot_kind'] == 'under':
            if pc['b'] - yt + 1 >= 5:
                eobs.append((pc['fi'], yt))
        elif pc['bot_kind'] == 'hit':
            if yt < geometry.hit_top - 3:
                eobs.append((pc['fi'], yt))
            else:
                elb.append((pc['fi'], yt))
    ehid = [(pc['fi'], (pc['a'], pc['bot'] + 1)) for pc in n['pcs']
            if pc['top_kind'] == 'hidden' and pc['bot_kind'] == 'edge' and not pc.get('ambig_low')]
    ehid += [(pc['fi'], (pc['a'], fall)) for pc in n.get('hidden_hit', [])]
    # A reliably visible bar digit requires at least 26 displayed rows.
    label_bounds = [(pc['fi'], (pc['bot'] + 1 - 25, pc['bot'] + 1))
                    for pc in n['pcs'] if pc.get('finger_margin', 0) > 200
                    and pc['bot'] is not None and pc['bot'] + 1 >= 26]
    ehid += label_bounds
    # Clipping can also constrain the trailing edge, even without a visible top border.
    clipped = [(pc['fi'], 0) for pc in n['pcs'] if pc['top_kind'] == 'clip'
               and pc['bot'] is not None and pc['bot'] >= 4]
    n['end_obs'] = len(eobs)
    n['end_hidden_top_obs'] = len(ehid)
    if eobs:
        end_constraints = (exact_intervals(geometry, eobs, 'end')
                           + exact_intervals(geometry, elb, 'end_lb')
                           + exact_intervals(geometry, ehid, 'end_hidden_top')
                           + exact_intervals(geometry, clipped, 'end_clip'))
        iv, out = robust_intersection(end_constraints)
        n['end_outliers'] = out
        n['e_lo'], n['e_hi'] = iv
    else:
        n['end_outliers'] = 0
        flags.append('end_hidden')
        n['e_lo'] = n['e_hi'] = None
    # hand: vote
    hv = collections.Counter(pc['hand'] for pc in n['pcs'] if pc['hand'])
    n['hand'] = hv.most_common(1)[0][0] if hv else None
    if len(hv) > 1 and hv.most_common(2)[1][1] > 0.2 * sum(hv.values()):
        flags.append('hand_conflict')
        n['hand'] = None
    # finger: bar glyph votes
    fv = collections.Counter(pc['finger'] for pc in n['pcs'] + n['extra']
                             if pc.get('finger') and pc.get('finger_margin', 0) > 200)
    n['finger_votes_bar'] = dict(fv)
    # keyboard: frames inside [t_hi, e_lo] where this note must be pressed
    kv = collections.Counter()
    vote_end = n['e_lo']
    if vote_end is None and competing:
        vote_end = min((other['t_est'] - geometry.lookahead / geometry.fall_height for other in competing
                        if other['t_est'] > n['t_est']),
                       default=None)
    if n['t_lo'] is not None and vote_end is not None:
        f0 = int(np.ceil(n['t_hi'] * FPS))
        f1 = int(np.floor(vote_end * FPS))
        for fi in range(f0, f1 + 1):
            now = frame_time(fi)
            if any(other is not n and other['p'] == m
                   and n['t_est'] < other['t_est'] <= now
                   and (other['e_est'] is None or other['e_est'] >= now)
                   for other in competing):
                continue
            if fi in keyb and m in keyb[fi]:
                h, f, mg = keyb[fi][m]
                if h == n['hand'] and mg > 200:
                    kv[f] += 1
    n['finger_votes_key'] = dict(kv)
    allv = fv + kv
    n['f'] = allv.most_common(1)[0][0] if allv else None
    if not allv:
        flags.append('finger_hidden')
    elif len(allv) > 1 and allv.most_common(2)[1][1] > 0.2 * sum(allv.values()):
        flags.append('finger_conflict')
        n["f"] = None
    if n['pcs'] and all('ambig' in pc for pc in n['pcs']):
        flags.append('polarity_ambiguous')
    n['flags'] = flags
    if taller and n['t_lo'] is not None and n['t_lo'] == n['t_hi']:
        onset = n['t_lo']
        fi = round(onset * FPS)
        pressed = keyb.get(fi, {}).get(m)
        confirmed = (frame_time(fi) == onset and pressed is not None
                     and pressed[:2] == (n['hand'], n['f']) and pressed[2] > 200
                     and any(lo == onset < hi for lo, hi in pixel_onsets))
        n['onset_touch'] = (confirmed, positive_width_intersection(onset_constraints))


def resolve_onset_touch(note, same_pitch):
    if 'onset_touch' not in note:
        return
    confirmed, (interval, outliers) = note['onset_touch']
    onset = note['t_lo']
    competing = any(other['pcs'] is not note['pcs'] and (other['hand'], other['f']) == (note['hand'], note['f'])
                    and (other['t_lo'] if other['t_lo'] is not None else other['t_est']) <= onset
                    and (other['e_hi'] is None or other['e_hi'] >= onset)
                    for other in same_pitch)
    if not confirmed or competing:
        note['t_lo'], note['t_hi'] = interval if interval is not None else (None, None)
        note['onset_outliers'] = outliers
        if interval is None:
            note['unresolved_touch'] = True
            note['flags'].append('onset_conflict')


def note_record(n):
    return dict(p=n['p'], hand=n['hand'], f=n['f'], t=[n['t_lo'], n['t_hi']], e=[n['e_lo'], n['e_hi']],
                frame_refined=n.get('frame_refined'),
                ambiguous=bool(n['flags']), flags=n['flags'], onset_obs=n['onset_obs'], onset_outliers=n['onset_outliers'],
                end_obs=n['end_obs'], end_outliers=n['end_outliers'],
                finger_votes_bar=n['finger_votes_bar'], finger_votes_key=n['finger_votes_key'])


def _frames_in(lo, hi):
    out = []
    for F in range(int(np.floor(lo * FPS)) - 1, int(np.ceil(hi * FPS)) + 2):
        if lo <= F / FPS <= hi:
            out.append(F)
    return out


def refine_frames(n, notes, keyb, above_hit):
    """Decide intervals that contain a frame time with the frame-level predicates
    (pressed key t0 <= now <= t0 + d, and 'still drawn' t0 + d >= now)."""
    m = n['p']
    n['frame_refined'] = []
    others = [o for o in notes if o is not n and o['p'] == m]

    def other_active(F):
        for o in others:
            a = o['t_lo'] if o['t_lo'] is not None else o['t_est']
            b = o['e_hi'] if o['e_hi'] is not None else a + 10
            if a - 0.02 <= F / FPS <= b + 0.02 and o['hand'] == n['hand'] and o['f'] == n['f']:
                return True
        return False
    if n['t_lo'] is not None:
        for F in _frames_in(n['t_lo'], n['t_hi']):
            if F not in keyb:
                n['flags'].append('onset_frame_unread')
                continue
            kb = keyb[F].get(m)
            now = F / FPS
            if kb is None:
                n['t_lo'] = float(np.nextafter(now, np.inf)); dec = 'gt'
            elif kb[0] == n['hand'] and kb[1] == n['f'] and not other_active(F):
                n['t_hi'] = now; dec = 'le'
            else:
                dec = None
                n['flags'].append('onset_frame_undecided')
            n['frame_refined'].append(('onset', F, dec))
    if n['e_lo'] is not None:
        for F in _frames_in(n['e_lo'], n['e_hi']):
            if F not in keyb:
                n['flags'].append('end_frame_unread')
                continue
            kb = keyb[F].get(m)
            now = F / FPS
            res = [pc for pc in above_hit.get((F, m), []) if pc['hand'] == n['hand']]
            if (kb is not None and kb[0] == n['hand'] and kb[1] == n['f'] and not other_active(F)) or \
                    (res and not other_active(F)):
                n['e_lo'] = now; dec = 'ge'
            elif kb is None and not above_hit.get((F, m)):
                n['e_hi'] = float(np.nextafter(now, -np.inf)); dec = 'lt'
            else:
                dec = None
                n['flags'].append('end_frame_undecided')
            n['frame_refined'].append(('end', F, dec))


def read_own_frames(frames, layout=CURRENT_LAYOUT, *, geometry=STYLE):
    """Read indexed RGB frames cropped to the falling field and keyboard."""
    pieces, keyboard = read_frames(geometry, frames, layout)
    return [note_record(note) for note in build_notes(pieces, keyboard, layout=layout, geometry=geometry)]


def read_video(path):
    from .media import video_info, video_layout
    width, height, fps = video_info(path)
    if width != W or height < H or fps != FPS:
        raise ValueError("Video dimensions or frame rate differ from the generator style")
    version, field = video_layout(path)
    geometry = STYLE
    if field is not None:
        base_height = field + STYLE.keyboard_height
        panel_height = height - base_height
        # The panel has an even sheet and an optional even pedal lane.
        if field <= STYLE.fall_height or field % 2 or panel_height < 2 or panel_height % 2:
            raise ValueError(f"Invalid field height {field} for a {height}-row video")
        geometry = replace(STYLE, height=base_height)
    layout = CURRENT_LAYOUT if version == 2 else LEGACY_LAYOUT
    return read_own_frames(((index, frame[-geometry.height:]) for index, frame in iter_frames(path)),
                           layout, geometry=geometry)


def generic_frames(frames, *, row, low, high, references, fps, colors, tolerance=45):
    """Scan calibrated key centres using RGB distances; colors maps hand to RGB."""
    black = {1, 3, 6, 8, 10}

    def position(pitch):
        octave, semitone = divmod(pitch, 12)
        white = [0, 2, 4, 5, 7, 9, 11]
        return octave * 7 + (white.index(semitone) if semitone not in black
                             else white.index(semitone - 1) + 0.5)

    (p1, x1), (p2, x2) = references
    distance = position(p2) - position(p1)
    if distance == 0 or fps <= 0 or not 0 <= low <= high <= 127 or not colors:
        raise ValueError("Invalid keyboard calibration")
    if len(colors) == 1:
        colors = {None: next(iter(colors.values()))}
    elif set(colors) != {"R", "L"}:
        raise ValueError("Provide one colour or separate R and L colours")
    colors = {hand: np.asarray(color, dtype=float) for hand, color in colors.items()}
    if any(color.shape != (3,) or np.any(color < 0) or np.any(color > 255)
           for color in colors.values()):
        raise ValueError("Colours must be RGB triples")
    pitches = list(range(low, high + 1))
    centres = [round(x1 + (position(p) - position(p1)) * (x2 - x1) / distance)
               for p in pitches]
    active, events = {}, []
    last = -1
    for index, frame in frames:
        last = index
        if not 0 <= row < frame.shape[0] or min(centres) < 0 or max(centres) >= frame.shape[1]:
            raise ValueError("Calibration is outside the frame")
        for p, x in zip(pitches, centres):
            rgb = frame[row, x].astype(float)
            hand = min(colors, key=lambda h: np.linalg.norm(rgb - colors[h]))
            lit = np.linalg.norm(rgb - colors[hand]) <= tolerance
            if p in active and (not lit or active[p][1] != hand):
                start, old_hand = active.pop(p)
                events.append(dict(p=p, hand=old_hand, f=None,
                                   t=[max(0, start - 1)/fps, start/fps],
                                   e=[(index - 1)/fps, index/fps], ambiguous=False, flags=[]))
            if lit and p not in active:
                active[p] = (index, hand)
    for p, (start, hand) in active.items():
        events.append(dict(p=p, hand=hand, f=None, t=[max(0, start-1)/fps, start/fps],
                           e=[last/fps, None], ambiguous=True, flags=["end_unread"]))
    return sorted(events, key=lambda n: (n["t"][0], n["p"]))


def run(args):
    import json
    from pathlib import Path
    from ..outputs import analysis_dir, refuse_existing
    target = Path(args.out) if args.out else analysis_dir(args.video) / "events.json"
    refuse_existing([target])
    if args.generic:
        from .media import video_info
        calibration = json.loads(Path(args.generic).read_text())
        if abs(calibration["fps"] - video_info(args.video)[2]) > 0.001:
            raise ValueError("Calibration fps differs from the video")
        colors = calibration.pop("colors")
        calibration["colors"] = {None if k == "all" else k: np.array(v) for k, v in colors.items()}
        events = generic_frames(iter_frames(args.video), **calibration)
    else:
        events = read_video(args.video)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x") as stream:
        json.dump(events, stream, indent=2)
    print(f"{len(events)} visible events written to {target}")
