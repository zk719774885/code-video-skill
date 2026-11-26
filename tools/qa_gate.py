"""成片六道机器质检闸（交付或送独立评委前必跑）：
一次运行自动核验：规格码率、响度与第 0 秒静音、意外黑帧、>3s 静止段（入场即停）、构图空场与字幕字高、硬切卡点误差与配音落位余量。

用法：
  python -X utf8 <技能目录>/tools/qa_gate.py 成片.mp4 [--sub 0.78:0.98] [--beats beats.json] [--voice voice.json]
"""
import json, os, subprocess, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import frame_metrics as FM


def opt(a, k, d=None):
    return a[a.index('--' + k) + 1] if '--' + k in a else d


def probe_info(path):
    r = subprocess.run(
        ['ffprobe', '-v', 'error', '-select_streams', 'v:0',
         '-show_entries', 'stream=width,height,r_frame_rate:format=duration,bit_rate',
         '-of', 'json', path],
        capture_output=True, text=True, encoding='utf-8'
    )
    d = json.loads(r.stdout)
    st = d['streams'][0]
    num, den = (st.get('r_frame_rate', '30/1').split('/') + ['1'])[:2]
    fps = float(num) / max(1.0, float(den))
    fmt = d['format']
    return int(st['width']), int(st['height']), fps, float(fmt['duration']), int(fmt.get('bit_rate', 0))


def check_audio(path):
    """测整体 LUFS、真峰值 dBTP、LRA，以及开头第 0 秒是否静音（防冷开场/封面忘垫配乐）。"""
    r = subprocess.run(
        ['ffmpeg', '-hide_banner', '-i', path, '-af', 'ebur128=peak=true', '-f', 'null', '-'],
        capture_output=True, text=True, encoding='utf-8', errors='ignore'
    ).stderr
    if 'Summary:' not in r:
        return None
    tail = r.rsplit('Summary:', 1)[1]
    def grab(label, unit):
        if label not in tail: return None
        return float(tail.split(label, 1)[1].split(unit, 1)[0].strip())
    lufs = grab('I:', 'LUFS')
    lra = grab('LRA:', 'LU')
    tp = grab('Peak:', 'dBFS')

    raw = subprocess.run(
        ['ffmpeg', '-v', 'error', '-t', '2.0', '-i', path, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
        capture_output=True
    ).stdout
    lead_sil = 0.0
    if len(raw) >= 640:
        wav = np.frombuffer(raw, np.float32)
        win = 320
        rms = np.sqrt(np.maximum(1e-12, np.mean(wav[:len(wav) // win * win].reshape(-1, win) ** 2, axis=1)))
        db = 20.0 * np.log10(rms)
        nz = np.where(db > -48.0)[0]
        lead_sil = float(nz[0] * 0.02) if len(nz) else 2.0
    return {'lufs': lufs, 'tp': tp, 'lra': lra, 'lead_silence': round(lead_sil, 2)}


def check_black(path):
    r = subprocess.run(
        ['ffmpeg', '-hide_banner', '-i', path, '-vf', 'blackdetect=d=0.2:pix_th=0.08', '-an', '-f', 'null', '-'],
        capture_output=True, text=True, encoding='utf-8', errors='ignore'
    ).stderr
    spans = []
    for line in r.splitlines():
        if 'black_start:' in line:
            s = float(line.split('black_start:')[1].split()[0])
            e = float(line.split('black_end:')[1].split()[0])
            spans.append((round(s, 2), round(e, 2)))
    return spans


def analyze_motion_and_comp(path, w, h, dur, sub_arg):
    """一次解码同时查：>3s 完全静止段、硬切时刻、构图空场与字幕像素高。"""
    band = None if sub_arg == 'none' else tuple(float(x) for x in sub_arg.split(':'))
    portrait = h > w
    scale_back = w / FM.W
    ts, subj, caps = [], [], []
    prev_g = None
    diffs, diff_ts = [], []
    step = 0.20
    for t, g in FM.frames(path, 0, dur, step, w, h):
        m = FM.detail_mask(g)
        body = m.copy()
        if band: body[int(band[0] * m.shape[0]):int(band[1] * m.shape[0])] = False
        sc, _ = FM.subject_scale(body)
        ts.append(round(t, 2))
        subj.append(sc * scale_back / h)
        caps.append(FM.caption_height(g, m, band) * scale_back if band else 0)
        if prev_g is not None:
            diffs.append(float(np.mean(np.abs(g - prev_g))))
            diff_ts.append(round(t, 2))
        prev_g = g

    static_spans = FM.spans(diff_ts, [d < 0.45 for d in diffs], step, 3.0) if diff_ts else []
    empty_sev = FM.spans(ts, [s < 0.07 for s in subj], step, 1.5) if ts else []
    empty_mid = [s for s in (FM.spans(ts, [s < 0.10 for s in subj], step, 1.5) if ts else [])
                 if not any(x[0] <= s[0] and s[1] <= x[1] for x in empty_sev)]
    need_px = 60 if portrait else 0.05 * h
    with_text = [(t, c) for t, c in zip(ts, caps) if c > 0]
    small_caps = [t for t, c in with_text if c < need_px * 0.9]
    med_cap = float(np.median([c for _, c in with_text])) if with_text else 0.0

    cuts = []
    if len(diffs) >= 5:
        da = np.array(diffs)
        med = max(1.5, float(np.median(da)))
        for i in range(1, len(da) - 1):
            if da[i] > max(14.0, med * 4.5) and da[i] >= da[i - 1] and da[i] >= da[i + 1]:
                cuts.append(diff_ts[i])

    return {
        'subj_median': round(float(np.median(subj)) * 100, 1) if subj else 0.0,
        'static_spans': static_spans,
        'empty_sev': empty_sev,
        'empty_mid': empty_mid,
        'need_px': round(need_px),
        'med_cap': round(med_cap),
        'has_text': bool(with_text),
        'text_count': len(with_text),
        'small_caps': small_caps,
        'cuts': cuts,
    }


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'):
        print(__doc__); return
    path = a[0]
    sub_arg = opt(a, 'sub', '0.78:0.98')
    beats_path = opt(a, 'beats')
    voice_path = opt(a, 'voice')

    w, h, fps, dur, br = probe_info(path)
    aud = check_audio(path)
    blacks = check_black(path)
    mc = analyze_motion_and_comp(path, w, h, dur, sub_arg)

    rows = []
    spec_ok = w >= 1080 or h >= 1080
    rows.append(('G1 规格编码', 'PASS' if spec_ok else 'WARN',
                 f'{w}×{h} @ {fps:.2f}fps · {dur:.1f}s · {br / 1e6:.1f} Mbps'))

    if aud is None or aud['lufs'] is None:
        rows.append(('G2 响度与起音', 'WARN', '未检测到音轨（若是无声中间件可忽略，成片必须混音）'))
    else:
        lufs_ok = -17.0 <= aud['lufs'] <= -13.0
        tp_ok = aud['tp'] is not None and aud['tp'] <= -0.8
        sil_ok = aud['lead_silence'] <= 0.35
        st = 'PASS' if (lufs_ok and tp_ok and sil_ok) else 'WARN'
        msg = f"I={aud['lufs']:.1f} LUFS (目标 -14~-16), TP={aud['tp']:.1f} dBTP (≤-1.0), LRA={aud['lra']:.1f} LU"
        if not sil_ok:
            msg += f" · ⚠ 片头静音 {aud['lead_silence']:.2f}s（可哥要求第 0 秒就有配乐，检查 addcover --music-under-cover）"
        rows.append(('G2 响度与起音', st, msg))

    non_edge_blacks = [b for b in blacks if not (b[0] <= 0.05 and b[1] <= 0.4) and not (b[1] >= dur - 0.5 and (b[1] - b[0]) <= 0.6)]
    rows.append(('G3 黑场检查', 'PASS' if not non_edge_blacks else 'WARN',
                 '无意外黑场' if not non_edge_blacks else f'黑场时段: {non_edge_blacks}'))

    rows.append(('G4 持续运动(>3s静止)', 'PASS' if not mc['static_spans'] else 'WARN',
                 '无 >3.0s 静止段' if not mc['static_spans'] else f"静止时段: {mc['static_spans'][:6]}"))

    emp = mc['empty_sev'] + mc['empty_mid']
    small_ratio = len(mc['small_caps']) / max(1, mc['text_count'])
    cap_ok = (not mc['has_text']) or (mc['med_cap'] >= mc['need_px'] * 0.9 and small_ratio <= 0.15)
    g5_st = 'FAIL' if mc['empty_sev'] else ('WARN' if (emp or not cap_ok) else 'PASS')
    cap_str = (f"字幕中位 {mc['med_cap']}px (要求 ≥{mc['need_px']}px, 偏小点 {len(mc['small_caps'])} 个)"
               if mc['has_text'] else '字幕带未检出文字')
    emp_str = '无 >1.5s 空场' if not emp else f"空场: {emp[:5]}"
    rows.append(('G5 主体与字幕字高', g5_st, f"主体中位 {mc['subj_median']}% · {emp_str} · {cap_str}"))

    g6_parts, g6_st = [], 'PASS'
    if beats_path and os.path.isfile(beats_path):
        bd = json.load(open(beats_path, encoding='utf-8-sig'))
        anchors = np.array(sorted(set(bd.get('beats', []) + [t for t, _ in bd.get('onsets', [])])))
        if len(anchors) and mc['cuts']:
            errs = [float(np.min(np.abs(anchors - c))) * fps for c in mc['cuts']]
            med_f = float(np.median(errs))
            g6_parts.append(f"检出 {len(mc['cuts'])} 处硬切，距最近拍/起音中位误差 {med_f:.1f} 帧")
            if med_f > 3.5: g6_st = 'WARN'
    if voice_path and os.path.isfile(voice_path):
        vd = json.load(open(voice_path, encoding='utf-8-sig'))
        if vd.get('lines'):
            tail_hold = dur - float(vd['lines'][-1]['t1'])
            g6_parts.append(f"末句旁白后画面停留 {tail_hold:.2f}s")
            if tail_hold < 0.8:
                g6_st = 'WARN'
                g6_parts.append('⚠ <0.8s 疑似落位即切')
    if not g6_parts:
        g6_parts.append('未传 --beats / --voice（按需传入可加测切点误差与末句停留）')
    rows.append(('G6 卡点与落位余量', g6_st, ' · '.join(g6_parts)))

    print(f'# 机器质检报告 · {os.path.basename(path)}\n')
    print('| 闸门 | 结果 | 实测详情 |')
    print('| :--- | :--- | :--- |')
    for name, st, detail in rows:
        icon = '✅ PASS' if st == 'PASS' else ('⚠️ WARN' if st == 'WARN' else '❌ FAIL')
        print(f'| {name} | {icon} | {detail} |')


if __name__ == '__main__':
    main()
