"""Align performances and compare their transcribed notes."""
import json
from pathlib import Path
from ..outputs import analysis_dir, refuse_existing
from .transcribe import transcribe, load_audio
import numpy as np

HOP = 1024
SR = 22050
TOL = 0.35          # seconds tolerance after warping for a note match

def chroma(path):
    import librosa
    y, sr = load_audio(path, SR), SR
    c = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=HOP)
    # light smoothing helps DTW stability
    c = librosa.util.normalize(c, axis=0)
    return c, len(y) / sr

def name(m):
    import librosa
    return librosa.midi_to_note(m, unicode=False)

def compare(wav_a, wav_b, notes_a, notes_b, transpose=0):
    import librosa
    transpose = int(transpose)
    ca, dur_a = chroma(wav_a)
    cb, dur_b = chroma(wav_b)
    if transpose:
        ca = np.roll(ca, transpose % 12, axis=0)  # emulate transposing A up
    for c in (ca, cb):
        c[:, np.linalg.norm(c, axis=0) == 0] = np.finfo(c.dtype).eps
    D, wp = librosa.sequence.dtw(X=ca, Y=cb, metric='cosine')
    wp = np.array(wp)[::-1]  # ascending
    ta = wp[:, 0] * HOP / SR
    tb = wp[:, 1] * HOP / SR
    # cost along path (normalized) as alignment-quality proxy
    path_cost = D[wp[-1, 0], wp[-1, 1]] / len(wp)
    # similarity per path step (1 - cosine dist of aligned frames)
    sims = np.array([1 - (1 - np.dot(ca[:, i], cb[:, j]) /
                     (np.linalg.norm(ca[:, i]) * np.linalg.norm(cb[:, j]) + 1e-9))
                     for i, j in wp[::max(1, len(wp)//500)]])

    def a_to_b(t):
        return float(np.interp(t, ta, tb))
    def b_to_a(t):
        return float(np.interp(t, tb, ta))

    def legacy(events):
        return [dict(onset=n['t'], midi=n['p'], velocity=n.get('velocity', 80)) for n in events]
    notes_a, notes_b = legacy(notes_a), legacy(notes_b)
    if transpose:
        notes_a = [{**n, 'midi': n['midi'] + transpose} for n in notes_a]

    def match(src, dst, warp):
        """for each src note, find unused dst note of same pitch nearest in warped time"""
        used = [False] * len(dst)
        dst_by_pitch = {}
        for idx, n in enumerate(dst):
            dst_by_pitch.setdefault(n['midi'], []).append(idx)
        results = []
        for n in src:
            t_w = warp(n['onset'])
            best, best_d = None, None
            for idx in dst_by_pitch.get(n['midi'], []):
                if used[idx]:
                    continue
                d = abs(dst[idx]['onset'] - t_w)
                if best is None or d < best_d:
                    best, best_d = idx, d
            if best is not None and best_d <= TOL:
                used[best] = True
                results.append({'src': n, 'dst': dst[best], 'dt': round(best_d, 3)})
            else:
                results.append({'src': n, 'dst': None, 't_warped': round(t_w, 3)})
        return results

    m_ab = match(notes_a, notes_b, a_to_b)   # notes in A matched to B
    m_ba = match(notes_b, notes_a, b_to_a)   # notes in B matched to A

    only_a = [r for r in m_ab if r['dst'] is None]   # A plays, B doesn't
    only_b = [r for r in m_ba if r['dst'] is None]   # B plays, A doesn't
    matched = len(m_ab) - len(only_a)

    def clusters(unmatched, key):
        """group unmatched notes into clusters <2s apart"""
        out = []
        cur = []
        for r in sorted(unmatched, key=lambda r: r['src']['onset']):
            if cur and r['src']['onset'] - cur[-1]['src']['onset'] > 2.0:
                out.append(cur); cur = []
            cur.append(r)
        if cur:
            out.append(cur)
        return [{
            'start': c[0]['src']['onset'],
            'end': c[-1]['src']['onset'],
            'n': len(c),
            'notes': [name(r['src']['midi']) for r in c][:24],
        } for c in out]

    report = {
        'duration_a': round(dur_a, 1), 'duration_b': round(dur_b, 1),
        'notes_a': len(notes_a), 'notes_b': len(notes_b),
        'matched': matched,
        'match_pct_of_a': round(100 * matched / max(1, len(notes_a)), 1),
        'match_pct_of_b': round(100 * (len(notes_b) - len(only_b)) / max(1, len(notes_b)), 1),
        'dtw_path_cost': round(float(path_cost), 4),
        'chroma_similarity_mean': round(float(np.mean(sims)), 3),
        'chroma_similarity_min': round(float(np.min(sims)), 3),
        'only_in_a_clusters': clusters(only_a, 'a'),
        'only_in_b_clusters': clusters(only_b, 'b'),
        'only_in_a': [
            {'t_a': r['src']['onset'], 't_b_est': r['t_warped'],
             'note': name(r['src']['midi']), 'vel': r['src']['velocity']}
            for r in only_a],
        'only_in_b': [
            {'t_b': r['src']['onset'], 't_a_est': r['t_warped'],
             'note': name(r['src']['midi']), 'vel': r['src']['velocity']}
            for r in only_b],
    }
    return report


def run(args):
    out = Path(args.out or analysis_dir(args.a) / "comparison.json")
    refuse_existing([out])
    report = compare(args.a, args.b, transcribe(args.a), transcribe(args.b), args.transpose)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("x") as stream:
        json.dump(report, stream, indent=2)
    print(out)
