"""音乐卡点与鼓件分层分析：测真实 BPM、最小二乘拍格、拍点、重拍及 kick/snare/hihat 分层，输出 JSON 给场景代码用。
用法：python -X utf8 beats.py music.mp3 [out.json] [--fps 30]
依赖：numpy、scipy、ffmpeg（先用 ffmpeg 解成 22050Hz 单声道）。
输出字段（时间单位均为秒，兼容旧版并扩展鼓件分层）：
- bpm / beat_period：经底鼓对齐消歧（防 0.5x/2x 翻倍误判）与最小二乘直线拟合校准后的 BPM 和拍长
- grid：{"t0", "period", "bpm", "residual_ms", "steady"} —— 等距拍格参数；steady=true 时可用 t0 + n*period 算任意拍
- beats / downbeats / downbeat_frames：每一拍 / 每小节首拍（4/4 拍，换镜踩这里）
- accents / onsets：全局强重音 / 10ms 精度强起音 [(t, 强度 0–1), ...]。**音效重击必须对齐 onsets**，防与真实鼓点错开形成双响
- kicks：40–160Hz 底鼓落点 [(t, 强度), ...] → 驱动冲击 / 骤缩 / 落印
- snares：150–500Hz + 1–3kHz 军鼓落点 [(t, 强度), ...] → 驱动硬切 / 换卡 / 构图翻转
- hihat_density：每秒 6–10kHz 高频节奏密度 [0–1, ...] → 决定该秒粒子与微动效的疏密
（最小二乘拍格与三频段鼓件分类思路参考 video-shotcraft music-beat-sync.md，Apache-2.0，算法用 numpy/scipy 独立实现。）
"""
import json, subprocess, sys
import numpy as np
from scipy.signal import butter, find_peaks, sosfilt

SR, HOP = 22050, 512


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def onset_env(x):
    n = 2048
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (n // 2, n // 2)), n)[::HOP] * np.hanning(n)
    mag = np.abs(np.fft.rfft(frames, axis=1))
    # 对数梅尔近似：按频率分 40 段求和后取对数
    edges = np.unique(np.geomspace(1, mag.shape[1] - 1, 41).astype(int))
    bands = np.log1p(np.add.reduceat(mag, edges, axis=1) * 10)
    flux = np.maximum(0, np.diff(bands, axis=0)).sum(1)
    flux = np.concatenate([[0], flux])
    flux -= np.convolve(flux, np.ones(16) / 16, 'same')  # 去局部均值
    return np.maximum(flux, 0)


def tempo(env, lo=70, hi=180):
    fps = SR / HOP
    ac = np.correlate(env, env, 'full')[len(env) - 1:]
    lags = np.arange(len(ac))
    bpms = 60 * fps / np.maximum(lags, 1)
    ok = (bpms >= lo) & (bpms <= hi)
    # 偏好 120 附近（对数高斯权重），避免倍频/半频误判
    w = np.exp(-0.5 * (np.log2(bpms / 120) / 0.9) ** 2)
    score = np.where(ok, ac * w, 0)
    lag = int(np.argmax(score))
    # 抛物线插值求亚帧精度
    if 1 <= lag < len(score) - 1:
        a, b, c = score[lag - 1:lag + 2]
        lag = lag + 0.5 * (a - c) / (a - 2 * b + c + 1e-9)
    return 60 * fps / lag


def track(env, bpm):
    fps = SR / HOP
    period = 60 / bpm * fps
    # 找最佳相位：拍格上 onset 能量之和最大
    phases = np.arange(0, period, 0.25)
    idx = lambda ph: np.round(np.arange(ph, len(env) - 1, period)).astype(int)
    best = max(phases, key=lambda ph: env[idx(ph)].sum())
    beats = idx(best)
    # 每拍在 ±10% 周期内吸附到最近的局部峰
    r = max(1, int(period * 0.1))
    snapped = [b - r + int(np.argmax(env[max(0, b - r):b + r + 1])) if b - r >= 0 else b for b in beats]
    beats_t = np.array(snapped) / fps
    # 小节第一拍：4 个相位里重音能量最大的那个
    strength = env[np.array(snapped)]
    k = int(np.argmax([strength[i::4].mean() for i in range(4)]))
    return beats_t, beats_t[k::4]


def onsets_fine(x, hop=220, top=40):
    """10ms 精度的强起音点（真正的鼓点/重击落点）：[(时间, 相对强度 0–1), ...]。"""
    n = 1024
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (n // 2, n // 2)), n)[::hop] * np.hanning(n)
    mag = np.abs(np.fft.rfft(frames, axis=1))
    edges = np.unique(np.geomspace(1, mag.shape[1] - 1, 33).astype(int))
    bands = np.log1p(np.add.reduceat(mag, edges, axis=1) * 10)
    flux = np.concatenate([[0], np.maximum(0, np.diff(bands, axis=0)).sum(1)])
    flux = np.maximum(0, flux - np.convolve(flux, np.ones(31) / 31, 'same'))
    fps = SR / hop
    pk, _ = find_peaks(flux, distance=int(0.25 * fps), prominence=np.percentile(flux, 98) * 0.5)
    pk = pk[np.argsort(flux[pk])[::-1][:top]]
    mx = flux[pk].max() if len(pk) else 1
    return sorted([round(float(p / fps), 3), round(float(flux[p] / mx), 2)] for p in pk)


def band_flux(x, lo, hi, hop=220):
    """指定频段的对数能量正差分包络（10ms 步长）。"""
    hi = min(hi, SR * 0.48)
    sos = butter(4, [lo, hi], btype='band', fs=SR, output='sos')
    y = sosfilt(sos, x)
    n = 1024
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, (n // 2, n // 2)), n)[::hop] * np.hanning(n)
    e = np.log1p(np.mean(frames ** 2, axis=1) * 400)
    flux = np.concatenate([[0.0], np.maximum(0.0, np.diff(e))])
    base = np.convolve(flux, np.ones(25) / 25, 'same')
    return np.maximum(0.0, flux - base)


def drum_bands(x, hop=220):
    """分层提取 kicks（底鼓）、snares（军鼓：中频体+高频脆度共现）、每秒 hihat 密度。"""
    fps = SR / hop
    fk = band_flux(x, 40, 160, hop)
    fs_body = band_flux(x, 150, 500, hop)
    fs_snap = band_flux(x, 1000, 3200, hop)
    fs = np.sqrt(fs_body * fs_snap)
    fh = band_flux(x, 6000, 10200, hop)

    def picks(f, min_dist=0.22, pct=97, top=60):
        if f.max() <= 1e-9:
            return []
        pk, _ = find_peaks(f, distance=int(min_dist * fps), prominence=max(1e-6, np.percentile(f, pct) * 0.45))
        pk = pk[np.argsort(f[pk])[::-1][:top]]
        mx = f[pk].max() if len(pk) else 1.0
        return sorted([round(float(p / fps), 3), round(float(f[p] / mx), 2)] for p in pk)

    sec_n = max(1, int(np.ceil(len(fh) / fps)))
    hh = [float(fh[int(s * fps):int((s + 1) * fps)].mean()) for s in range(sec_n)]
    hmax = max(hh) if hh and max(hh) > 1e-9 else 1.0
    hh_norm = [round(v / hmax, 2) for v in hh]
    return picks(fk, 0.24, 96, 60), picks(fs, 0.24, 97, 50), hh_norm


def resolve_octave_and_fit(env, raw_bpm, kicks):
    """用底鼓落点检验 0.5x / 1x / 2x 候选速度（防 70↔140 翻倍），再对拍序列做最小二乘直线拟合。"""
    cands = [b for b in (raw_bpm * 0.5, raw_bpm, raw_bpm * 2.0) if 58 <= b <= 190] or [raw_bpm]
    kt = np.array([t for t, s in kicks if s >= 0.3]) if kicks else np.array([])
    best_bpm, best_score = raw_bpm, -1e9
    for cb in cands:
        bt, _ = track(env, cb)
        if len(bt) < 4:
            continue
        if len(kt) >= 4:
            dist = np.min(np.abs(kt[:, None] - bt[None, :]), axis=1)
            tol = 0.08 * (60.0 / cb)
            on_beat = float(np.mean(dist <= max(0.035, tol)))
            prior = float(np.exp(-0.5 * (np.log2(cb / 115.0) / 0.75) ** 2))
            sc = on_beat * 0.75 + prior * 0.25
        else:
            sc = float(np.exp(-0.5 * (np.log2(cb / 120.0) / 0.8) ** 2))
        if sc > best_score:
            best_score, best_bpm = sc, cb

    beats, downs = track(env, best_bpm)
    if len(beats) >= 4:
        idx = np.arange(len(beats), dtype=np.float64)
        A = np.vstack([idx, np.ones_like(idx)]).T
        (T, t0), *_ = np.linalg.lstsq(A, beats, rcond=None)
        res_ms = float(np.percentile(np.abs(beats - (t0 + idx * T)), 90) * 1000.0)
        fit_bpm = 60.0 / T if T > 0 else best_bpm
    else:
        T, t0, res_ms, fit_bpm = 60.0 / best_bpm, float(beats[0]) if len(beats) else 0.0, 0.0, best_bpm
    grid = {
        't0': round(float(t0), 4),
        'period': round(float(T), 5),
        'bpm': round(float(fit_bpm), 2),
        'residual_ms': round(res_ms, 1),
        'steady': bool(res_ms <= 18.0),
    }
    return fit_bpm, beats, downs, grid


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    raw_args = sys.argv[1:]
    vfps = int(raw_args[raw_args.index('--fps') + 1]) if '--fps' in raw_args else 30
    skip = {raw_args.index('--fps'), raw_args.index('--fps') + 1} if '--fps' in raw_args else set()
    args = [v for i, v in enumerate(raw_args) if i not in skip and not v.startswith('--')]
    if not args:
        print(__doc__)
        return
    path = args[0]
    x = load(path)
    env = onset_env(x)
    raw_bpm = tempo(env)
    kicks, snares, hh_density = drum_bands(x)
    bpm, beats, downs, grid = resolve_octave_and_fit(env, raw_bpm, kicks)
    fps = SR / HOP
    pk, _ = find_peaks(env, distance=int(0.4 * fps), prominence=np.percentile(env, 99) * 0.5)
    acc = pk[np.argsort(env[pk])[::-1][:12]]
    out = {
        'file': path, 'duration': round(len(x) / SR, 3), 'bpm': round(float(bpm), 2),
        'beat_period': round(60 / float(bpm), 4),
        'grid': grid,
        'beats': [round(float(t), 3) for t in beats],
        'downbeats': [round(float(t), 3) for t in downs],
        'downbeat_frames': [int(round(float(t) * vfps)) for t in downs],
        'accents': sorted(round(float(t), 3) for t in acc / fps),
        'onsets': onsets_fine(x),
        'kicks': kicks,
        'snares': snares,
        'hihat_density': hh_density,
    }
    s = json.dumps(out, ensure_ascii=False, indent=1)
    if len(args) > 1:
        open(args[1], 'w', encoding='utf-8').write(s)
    steady_tag = f"稳拍网格(残差±{grid['residual_ms']}ms)" if grid['steady'] else f"变速曲(残差±{grid['residual_ms']}ms)"
    print(f"BPM {out['bpm']} ({steady_tag})  拍长 {out['beat_period']}s  拍数 {len(out['beats'])}  kick {len(kicks)} / snare {len(snares)}")
    print(f"小节首拍 {out['downbeats'][:6]}...  重音 {out['accents'][:8]}")


if __name__ == '__main__':
    main()
