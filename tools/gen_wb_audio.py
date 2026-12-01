"""离线生成单词手册的读音（Kokoro TTS，Apache-2.0）：字母名、单个音素（纯辅音从音节里切出来）、字母块、单词、例句。
输出 static/wb/*.mp3 + static/wb/index.json（key → 文件名）。"""
import hashlib, json, os, re, subprocess, sys, tempfile
import numpy as np, soundfile as sf
sys.path.insert(0, sys.argv[1]); import lq_words as L
from kokoro_onnx import Kokoro
OUT = os.path.join(sys.argv[1], 'static', 'wb'); os.makedirs(OUT, exist_ok=True)
K = Kokoro('/tmp/claude-0/kok/kokoro-v1.0.onnx', '/tmp/claude-0/kok/voices-v1.0.bin')
V = 'bf_emma'; SR = 24000
VOW = set('iɪeɛæaʌɒʊəɜɑɔu')

def kp(ipa):
    s = ipa.strip().strip('/').replace('(r)', '').replace(':', 'ː').replace('g', 'ɡ').replace('ɪə', 'iə').replace('æ', 'a').replace('r', 'ɹ')
    s = s.replace('tʃ', 'ʧ').replace('dʒ', 'ʤ') if False else s
    return re.sub(r'e(?![ɪə])', 'ɛ', s)

def syn(t, ph=True):
    a, sr = K.create(t, voice=V, speed=1.0, lang='en-gb', is_phonemes=ph)
    assert sr == SR; return np.asarray(a, dtype=np.float32)

def frames(a):
    f = SR // 100; out = []
    for i in range(0, len(a) - f, f):
        x = a[i:i + f]; X = np.abs(np.fft.rfft(x * np.hanning(f))) ** 2; q = np.fft.rfftfreq(f, 1 / SR)
        ac = np.correlate(x, x, 'full')[f - 1:]; v = ac[SR // 400:SR // 70].max() / ac[0] if ac[0] > 1e-9 else 0
        out.append((X.sum(), X[(q > 1000) & (q < 3000)].sum(), X[q > 3500].sum(), v))
    return np.array(out)

def db(x, m): return 10 * np.log10(x / m + 1e-12)

def active(F):
    t = F[:, 0]; on = np.where(t > t.max() * 1e-3)[0]; return on[0], on[-1] + 1

def band(a, lo, hi, win=0.025):
    w = int(SR * win); h = SR // 100; out = []
    for i in range(0, max(1, len(a) - w), h):
        x = a[i:i + w]; X = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2; q = np.fft.rfftfreq(len(x), 1 / SR)
        out.append(X[(q >= lo) & (q < hi)].sum())
    return np.array(out)

def head(c, extra=0):                    # 「辅音 + ɑː」从开头切到元音开始（ɑː 的第一共振峰 500~1200Hz 冲上来的地方）
    a = syn(c + 'ɑː'); F = frames(a); s, e = active(F)
    f1 = band(a, 500, 1200); m = f1.max()
    on = int(np.argmax(f1 > m * 0.1))    # 比最强处低 10dB 以内 = 元音开始
    return a[s * SR // 100:on * SR // 100 + extra * SR // 1000]

def tail(c):                              # 「ɑː + 辅音」从元音结束切到尾巴
    a = syn('ɑː' + c); F = frames(a); s, e = active(F)
    mid = db(F[:, 1], F[:, 1].max()); voi = F[:, 3] > 0.5
    pk = s + int(np.argmax(F[s:e, 0]))
    b = None
    for i in range(pk, e):
        if not voi[i] or mid[i] < -18: b = i; break
    b = b if b is not None else e
    return a[b * SR // 100:e * SR // 100]

FINAL = {'s', 'z', 'ʃ', 'ʒ', 'f', 'v', 'θ', 'ð', 'ks', 'ts', 'dz', 'ld', 'nd', 'nt', 'dn', 'ml', 'ŋ'}
VOICED_STOP = {'b', 'd', 'ɡ'}
CONT = {'m', 'n', 'ŋ', 'l', 'ɹ', 'w', 'j', 's', 'z', 'ʃ', 'ʒ', 'f', 'v', 'θ', 'ð', 'h'}

def consonant(c):
    a = tail(c) if c in FINAL else head(c, 45 if c in VOICED_STOP else 0)
    return a, (0.28 if c in CONT else None)

def fade(a, ms=12):
    n = min(len(a) // 3, SR * ms // 1000)
    if n > 1: a = a.copy(); a[:n] *= np.linspace(0, 1, n); a[-n:] *= np.linspace(1, 0, n)
    return a

def write(key, a, target=None, tempo=None):
    a = fade(a); a = a / (np.abs(a).max() + 1e-9) * 0.9
    a = np.concatenate([np.zeros(SR // 50, np.float32), a, np.zeros(SR // 25, np.float32)])
    name = hashlib.md5(key.encode('utf-8')).hexdigest()[:12] + '.mp3'
    tmp = tempfile.mktemp(suffix='.wav'); sf.write(tmp, a, SR)
    flt = []
    if target and len(a) / SR < target: t = max(0.5, len(a) / SR / target); flt.append('atempo=%.3f' % t)
    if tempo: flt.append('atempo=%.3f' % tempo)
    cmd = ['ffmpeg', '-loglevel', 'error', '-y', '-i', tmp] + (['-af', ','.join(flt)] if flt else []) + ['-ac', '1', '-ar', '22050', '-b:a', '48k', os.path.join(OUT, name)]
    subprocess.check_call(cmd); os.remove(tmp)
    IDX[key] = name

IDX = {}
ALIAS = {}
def snd(ipa):                              # 一个读音（/.../）→ key，没生成过就生成
    p = kp(ipa)
    if not p: return None
    key = 'p:' + p
    ALIAS[ipa] = key
    if key in IDX: return key
    if any(ch in VOW for ch in p):
        a = syn(p); F = frames(a); s, e = active(F); a = a[s * SR // 100:e * SR // 100]
        write(key, a, target=0.45 if len(p) <= 2 else None)
    else:
        a, tg = consonant(p); write(key, a, target=tg)
    return key

def word(w, tempo=0.88):
    key = 'w:' + w.lower()
    if key not in IDX: write(key, syn(w, False), tempo=tempo)
    return key

LETTER = dict(zip('abcdefghijklmnopqrstuvwxyz', 'eɪ biː siː diː iː ɛf ʤiː eɪʧ aɪ ʤeɪ keɪ ɛl ɛm ɛn əʊ piː kjuː ɑː ɛs tiː juː viː dˈʌbəljuː ɛks waɪ zɛd'.split()))
LSOUND = L.LETTER_SOUND
for ch, ph in LETTER.items():
    a = syn(ph.replace('ʤ', 'dʒ').replace('ʧ', 'tʃ')); F = frames(a); s, e = active(F); write('l:' + ch, a[s * SR // 100:e * SR // 100])
    snd(LSOUND[ch])
for x in L.ALPHABET: word(x[1])
for g in L.PHONICS:
    for x in g[2]: snd(x[1]); word(x[2])
for g in L.IPA:
    for x in g[1]: snd(x[0]); word(x[1])
for w, v in L._D.items():
    word(w)
    for p in v[2].split('|'):
        if ':' in p and p.split(':', 1)[1].startswith('/'): snd(p.split(':', 1)[1])
    if v[3]:
        k = 's:' + w.lower()
        if k not in IDX: write(k, syn(v[3], False), tempo=0.92)
json.dump({'v': 1, 'f': IDX, 'a': ALIAS}, open(os.path.join(OUT, 'index.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print('files', len(IDX), sum(os.path.getsize(os.path.join(OUT, f)) for f in set(IDX.values())) // 1024, 'KB')
