"""Professional piano fingering engine.

Dynamic programming over the whole piece per hand, with an ergonomic cost
model based on Parncutt et al. (1997) "An ergonomic model of keyboard
fingering for melodic fragments" plus standard pedagogy rules:

 - avoid thumb (1) and pinky (5) on black keys unless unavoidable (octaves,
   wide chords, whole-hand-on-black figures)
 - finger-pair span comfort tables (stretch penalties outside comfort zone)
 - thumb-passing costs (higher when passing onto a black key)
 - hand-position-change costs, weak-finger (4) usage cost
 - same-finger on different pitch penalty (breaks legato), scaled by gap
 - chords: monotonic finger order, span feasibility, per-note black-key rules

Global optimum via Viterbi DP: states = finger assignment per onset event.
"""
import itertools

BLACK = {1, 3, 6, 8, 10}

def is_black(p):
    return p % 12 in BLACK

# Finger-pair span table (semitones), RH orientation, from Parncutt 1997:
# (minPrac, minComf, minRel, maxRel, maxComf, maxPrac)
SPAN = {
    (1, 2): (-5, -3, 1, 5, 8, 10),
    (1, 3): (-4, -2, 3, 7, 10, 12),
    (1, 4): (-3, -1, 5, 9, 12, 14),
    (1, 5): (-1, 1, 7, 10, 13, 15),
    (2, 3): (1, 1, 1, 2, 3, 5),
    (2, 4): (1, 1, 3, 4, 5, 7),
    (2, 5): (2, 2, 5, 6, 8, 10),
    (3, 4): (1, 1, 1, 2, 2, 4),
    (3, 5): (1, 1, 3, 4, 5, 7),
    (4, 5): (1, 1, 1, 2, 3, 5),
}

# rule weights
W_STRETCH = 2.0          # per semitone beyond comfort
W_SMALL = 1.0            # per semitone under minRel
W_LARGE = 1.0            # per semitone over maxRel
W_WEAK4 = 0.3            # using finger 4
W_THUMB_BLACK = 8.0      # thumb on black key
W_FIVE_BLACK = 10.0      # pinky on black key
W_SAME_FINGER = 12.0     # same finger, different pitch, legato context
W_PASS = 1.0             # thumb passing
W_PASS_BLACK = 3.0       # thumb passing landing thumb on black
W_POSCHANGE = 0.6        # per semitone of hand reposition beyond span
INFEAS = 1e9

def span_cost(fa, pa, fb, pb, hand):
    """Cost of fingers fa on pitch pa followed-by/with fb on pb (fa != fb)."""
    if fa == fb:
        return None
    (i, pi_), (j, pj) = sorted([(fa, pa), (fb, pb)])
    d = (pj - pi_) if hand == 'R' else (pi_ - pj)
    mp, mc, mr_lo, mr_hi, xc, xp = SPAN[(i, j)]
    if d < mp or d > xp:
        return INFEAS
    c = 0.0
    if d < mc:
        c += W_STRETCH * (mc - d)
    elif d > xc:
        c += W_STRETCH * (d - xc)
    if d < mr_lo:
        c += W_SMALL * (mr_lo - d)
    elif d > mr_hi:
        c += W_LARGE * (d - mr_hi)
    return c

def local_cost(pitches, fingers, hand):
    """Cost of one event (single note or chord) in isolation."""
    c = 0.0
    for p, f in zip(pitches, fingers):
        if f == 1 and is_black(p):
            c += W_THUMB_BLACK
        if f == 5 and is_black(p):
            c += W_FIVE_BLACK
        if f == 4:
            c += W_WEAK4
    # chord internal spans
    for a in range(len(pitches)):
        for b in range(a + 1, len(pitches)):
            sc = span_cost(fingers[a], pitches[a], fingers[b], pitches[b], hand)
            if sc is None:
                return INFEAS
            c += sc
    return c

def chord_states(pitches, hand):
    """All feasible finger tuples for sorted-ascending pitches."""
    k = len(pitches)
    states = []
    for combo in itertools.combinations((1, 2, 3, 4, 5), k):
        fingers = list(combo) if hand == 'R' else list(reversed(combo))
        if local_cost(pitches, fingers, hand) < INFEAS:
            states.append(tuple(fingers))
    return states

def transition_cost(p_pitches, p_fingers, pitches, fingers, gap, hand):
    """Cost of moving from previous event to current event."""
    # gap weight: fast legato passages -> full cost; after a rest the hand
    # repositions freely
    w = 1.0 if gap < 0.15 else (0.55 if gap < 0.35 else (0.25 if gap < 0.8 else 0.08))
    c = 0.0
    # pair each current note with nearest previous note
    for p, f in zip(pitches, fingers):
        q, g = min(zip(p_pitches, p_fingers), key=lambda t: abs(t[0] - p))
        if abs(p - q) > 14:
            # leap beyond any hand span: the hand repositions in the air --
            # finger choice is free, cost is the same for every finger
            c += (W_POSCHANGE * 10 + 4.0) * w * 0.6
            continue
        if f == g:
            if p != q:
                # same finger different pitch: bad in legato, ok after rest
                jump = abs(p - q)
                c += W_SAME_FINGER * w * (1.0 if jump <= 12 else 0.6)
        elif p == q:
            # finger substitution on a repeated note: cheap, no span rules
            c += 0.5 * w
        else:
            # thumb crossing (passing) is its own technique -- span rules do
            # not apply to it, it has a dedicated (cheap-ish) cost
            crossed = False
            if 1 in (f, g) and len(pitches) == 1 and len(p_pitches) == 1:
                asc = p > q
                crossed = (g == 1 and f > 1 and ((hand == 'R' and not asc) or
                                                 (hand == 'L' and asc))) or \
                          (f == 1 and g > 1 and ((hand == 'R' and asc) or
                                                 (hand == 'L' and not asc)))
            if crossed:
                c += (W_PASS + 0.25 * min(abs(p - q), 12)) * w
                if f == 1 and is_black(p):
                    c += W_PASS_BLACK * w        # thumb lands on black
                if g == 1 and is_black(q):
                    c += W_PASS_BLACK * 0.5 * w  # crossing over thumb on black
                if 5 in (f, g):
                    c += 5.0 * w                 # passing to/from pinky: avoid
            else:
                sc = span_cost(g, q, f, p, hand)
                if sc is None or sc >= INFEAS:
                    # not reachable as a stretch -> hand shift
                    c += W_POSCHANGE * w * min(abs(p - q), 14) + 5.0 * w
                else:
                    c += sc * w
    return c

def assign_fingering(events, hand):
    """events: [{'t':sec,'d':sec,'pitches':[midi asc]}] -> list of finger tuples."""
    n = len(events)
    all_states = [chord_states(e['pitches'], hand) for e in events]
    all_local = [[local_cost(e['pitches'], list(st), hand) for st in sts]
                 for e, sts in zip(events, all_states)]
    # DP
    prev_cost = list(all_local[0])
    back = [[0] * len(s) for s in all_states]
    for i in range(1, n):
        e, pe = events[i], events[i - 1]
        gap = max(0.0, e['t'] - pe['t'] - pe['d'])
        overlap_gap = max(0.0, e['t'] - pe['t'])  # onset distance
        eff_gap = gap if gap > 0 else min(overlap_gap, 0.14)
        cur_cost = []
        for si, st in enumerate(all_states[i]):
            best, bj = INFEAS * 2, 0
            for sj, pst in enumerate(all_states[i - 1]):
                if prev_cost[sj] >= INFEAS:
                    continue
                tc = transition_cost(pe['pitches'], pst, e['pitches'], st,
                                     eff_gap, hand)
                v = prev_cost[sj] + tc
                if v < best:
                    best, bj = v, sj
            cur_cost.append(best + all_local[i][si])
            back[i][si] = bj
        prev_cost = cur_cost
    # backtrack
    si = min(range(len(prev_cost)), key=lambda k: prev_cost[k])
    out = [None] * n
    for i in range(n - 1, -1, -1):
        out[i] = all_states[i][si]
        si = back[i][si]
    return out
