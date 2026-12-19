"""Chroma DTW comparison of audio or video soundtracks."""
import subprocess
from pathlib import Path

from ..external import find_program
from ..outputs import analysis_dir, refuse_existing


def extract_audio(source, out):
    out = Path(out)
    refuse_existing([out])
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([find_program("ffmpeg"), "-v", "error", "-n", "-i", str(source),
                    "-map", "0:a:0", "-vn", "-c:a", "pcm_s16le", str(out)],
                   check=True, timeout=300)
    return out


def window(value):
    start, end = map(float, value.split("-"))
    if not 0 <= start < end:
        raise ValueError("Expected START-END in seconds")
    return start, end


def cut_samples(y, sr, cut=None, section=None):
    if section:
        start, end = (round(t*sr) for t in section)
        y = y[start:end]
    if cut:
        import numpy as np
        start, end = (round(t*sr) for t in cut)
        y = np.concatenate((y[:start], y[end:]))
    return y


def load_chroma(path, cut=None, section=None, sr=22050, hop=2048):
    import numpy as np
    import librosa
    raw = subprocess.run([find_program("ffmpeg"), "-v", "error", "-i", str(path),
                          "-map", "0:a:0", "-vn", "-ac", "1", "-ar", str(sr),
                          "-f", "f32le", "-"], capture_output=True, check=True,
                         timeout=300).stdout
    y = cut_samples(np.frombuffer(raw,dtype="<f4"),sr,cut,section)
    y, _ = librosa.effects.trim(y,top_db=30)
    if not len(y) or not np.any(y):
        raise ValueError("Empty or silent audio")
    c = librosa.feature.chroma_cqt(y=y,sr=sr,hop_length=hop)
    c = librosa.decompose.nn_filter(c,aggregate=np.median,metric="cosine")
    return c,len(y)/sr


def verify_audio(ref,test,cut=None,section=None):
    import numpy as np
    import librosa
    a, da = load_chroma(ref,section=section)
    b, db = load_chroma(test,cut=cut,section=section)
    # Zero chroma columns have undefined cosine distance in scipy.
    for c in (a,b):
        c[:,np.linalg.norm(c,axis=0)==0] = np.finfo(c.dtype).eps
    _, path = librosa.sequence.dtw(X=a,Y=b,metric="cosine")
    path = path[::-1]
    x,y = a[:,path[:,0]],b[:,path[:,1]]
    sims = np.sum(x*y,axis=0)/(np.linalg.norm(x,axis=0)*np.linalg.norm(y,axis=0))
    sims = np.clip(sims,0,1)
    segments = [dict(start=float(p[0,0]*2048/22050),end=float(p[-1,0]*2048/22050),
                     similarity=float(s.mean()))
                for p,s in zip(np.array_split(path,10),np.array_split(sims,10)) if len(s)]
    return dict(overall=float(sims.mean()),segments=segments,reference_duration=da,
                test_duration=db,linearity=float(np.corrcoef(path.T)[0,1]) if len(path)>1 else 1.0)


def run(args):
    import json
    cut = window(args.cut) if args.cut else None
    section = window(args.section) if args.section else None
    print(json.dumps(verify_audio(args.ref, args.test, cut, section), indent=2))


def extract(args):
    print(extract_audio(args.video,args.out or analysis_dir(args.video)/"audio.wav"))
