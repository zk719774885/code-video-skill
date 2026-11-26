"""成片构图量化：主体有多大、哪里是空场、字幕在屏幕上实际多高。规则见 references/composition.md。
用法：
  视频：python -X utf8 frame_metrics.py 成片.mp4 [--step 0.25] [--sub 0.78:0.98] [--from 0 --to 结尾] [--csv out.csv]
  图片：python -X utf8 frame_metrics.py 风格帧/*.jpg [--sub 0.78:0.98]    （支持单张图、图片目录或通配符，审风格帧无需先拼 mp4）
  --sub a:b   字幕所在的竖直带（占帧高的比例，默认 0.78–0.98；竖屏字幕偏上时自己改，如 0.62:0.80）；--sub none 不测字幕
输出：
  · 主体尺度：每个采样帧里最大物体的「尺度」占帧高的比例。尺度 = max(高, min(宽, 4×高)/2.5)：
    方块看高度；一行大字这种宽而矮的物体按宽度折算一部分，免得整行标题被当成「小东西」。
  · 空场：主体尺度 < 10% 帧高、持续超过 1.5 秒的时段（< 7% 记为严重）。
  · 字幕字高：字幕带里真实文字笔划行的像素高度（用横向竖笔划跳变过滤掉撕纸底条/色块底框，只量字形本身）。
    横屏要求 ≥ 5% 帧高（1080p 约 54px）；竖屏按缩到 480px 宽仍可读：≥ 60px（1080 宽）。测量误差约 ±15%，只当提示。
原理：灰度轻度模糊（压掉纸纹、颗粒）后求梯度，梯度强的地方是「有东西」，闭运算把轮廓和笔画连成块，再取连通块外框。
它只是量尺，不是审美：数字异常的地方抽帧看一眼再下结论（大面积纯色主体、整屏纹理背景会骗过它）。
"""
import glob, os, subprocess, sys
import numpy as np
from scipy import ndimage as ndi

W = 480   # 分析分辨率（宽）
IMG_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}


def opt(a, k, d=None):
    return a[a.index('--' + k) + 1] if '--' + k in a else d


def probe(path):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration',
                        '-of', 'default=nw=1', path], capture_output=True, text=True).stdout
    d = dict(l.split('=') for l in r.split() if '=' in l)
    return int(d['width']), int(d['height']), float(d['duration'])


def frames(path, t0, t1, step, w, h):
    """按 step 秒取帧，缩到 W 宽的灰度图。"""
    hh = round(h * W / w / 2) * 2
    cmd = ['ffmpeg', '-v', 'error', '-ss', str(t0), '-t', str(t1 - t0), '-i', path, '-vf', f'fps=1/{step},scale={W}:{hh},format=gray', '-f', 'rawvideo', '-']
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    n = W * hh
    i = 0
    while True:
        buf = p.stdout.read(n)
        if len(buf) < n: break
        yield t0 + i * step, np.frombuffer(buf, np.uint8).reshape(hh, W).astype(np.float32)
        i += 1


def detail_mask(g):
    s = ndi.gaussian_filter(g, 1.5)
    mag = np.hypot(ndi.sobel(s, 0), ndi.sobel(s, 1)) / 8
    return mag > 6


def subject_scale(m):
    """最大物体的尺度（像素，分析分辨率下）和它的外框。"""
    H, Wd = m.shape
    c = ndi.binary_closing(m, np.ones((7, 7)), iterations=2)
    c = ndi.binary_closing(c, np.ones((1, 15)))          # 一行字的字与字连起来
    c = ndi.binary_fill_holes(c)
    lab, n = ndi.label(c)
    best, box = 0.0, None
    for sl in ndi.find_objects(lab):
        hgt, wid = sl[0].stop - sl[0].start, sl[1].stop - sl[1].start
        if hgt * wid < 0.0015 * H * Wd: continue
        if hgt > 0.97 * H and wid > 0.97 * Wd: continue   # 整屏边框、满屏纹理
        if hgt <= 2: continue                              # 细线（地平线、分隔线）
        sc = max(hgt, min(wid, 4 * hgt) / 2.5)
        if sc > best: best, box = sc, sl
    return best, box


def caption_height(g, m, band):
    """字幕带里真实字形行的高度（分析分辨率像素）。
    用横向梯度 |∂g/∂x| 的多笔划簇过滤掉纯色/撕纸底条的上下横边和左右两道竖边，避免把整条底框高当成字高。
    """
    H = g.shape[0]
    a, b = int(band[0] * H), int(band[1] * H)
    if b <= a + 3:
        return 0
    min_h = max(4, int(round(0.013 * H)))   # 过滤 <1.3% 帧高的纸纹、印章边或刚露头的过渡碎屑
    sg = ndi.gaussian_filter(g[a:b], 0.8)
    dx = np.abs(np.diff(sg, axis=1)) > 13
    row_clusters = np.zeros(dx.shape[0], dtype=int)
    for r in range(dx.shape[0]):
        row = ndi.binary_closing(dx[r], np.ones(3))
        _, nc = ndi.label(row)
        row_clusters[r] = nc
    stroke_rows = row_clusters >= 4
    if stroke_rows.any():
        stroke_rows = ndi.binary_closing(stroke_rows, np.ones(3))
        lab, _ = ndi.label(stroke_rows)
        hs = [s[0].stop - s[0].start for s in ndi.find_objects(lab)]
        hs = [x for x in hs if min_h <= x <= int(0.45 * (b - a) + 8)]
        if hs:
            return max(hs)
    sub = ndi.binary_closing(m[a:b], np.ones((1, 9)))     # 只横向连笔画，两行字幕不能粘成一行
    rows = sub.sum(1) > max(6, 0.01 * sub.shape[1])
    lab, n = ndi.label(rows)
    hs = [s[0].stop - s[0].start for s in ndi.find_objects(lab)]
    hs = [x for x in hs if min_h <= x <= int(0.55 * (b - a))]
    return max(hs) if hs else 0


def spans(ts, flags, step, min_dur):
    out, start = [], None
    for t, f in zip(ts + [ts[-1] + step], flags + [False]):
        if f and start is None: start = t
        if not f and start is not None:
            if t - start > min_dur: out.append((start, t))
            start = None
    return out


def load_image_gray(path):
    """读取单张图片并缩放到 W 宽灰度，支持中文路径。返回 (orig_w, orig_h, gray_float32)。"""
    from PIL import Image
    im = Image.open(path).convert('L')
    w, h = im.size
    hh = round(h * W / w / 2) * 2
    im_s = im.resize((W, hh), Image.Resampling.BILINEAR)
    return w, h, np.asarray(im_s, dtype=np.float32)


def collect_images(inputs):
    paths = []
    for inp in inputs:
        if os.path.isdir(inp):
            paths.extend(sorted(os.path.join(inp, f) for f in os.listdir(inp) if os.path.splitext(f)[1].lower() in IMG_EXTS))
        elif any(ch in inp for ch in '*?['):
            paths.extend(sorted(p for p in glob.glob(inp) if os.path.splitext(p)[1].lower() in IMG_EXTS))
        elif os.path.splitext(inp)[1].lower() in IMG_EXTS and os.path.isfile(inp):
            paths.append(inp)
    return paths


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a:
        print(__doc__); return
    opt_keys = {'--step', '--sub', '--from', '--to', '--csv'}
    pos = []
    i = 0
    while i < len(a):
        if a[i] in opt_keys:
            i += 2
        elif a[i].startswith('--'):
            i += 1
        else:
            pos.append(a[i]); i += 1
    sub = opt(a, 'sub', '0.78:0.98')
    band = None if sub == 'none' else tuple(float(x) for x in sub.split(':'))

    img_paths = collect_images(pos)
    if img_paths:
        for p in img_paths:
            w, h, g = load_image_gray(p)
            portrait = h > w
            scale_back = w / W
            m = detail_mask(g)
            body = m.copy()
            if band: body[int(band[0] * m.shape[0]):int(band[1] * m.shape[0])] = False
            sc, _ = subject_scale(body)
            ratio = sc * scale_back / h
            cap = caption_height(g, m, band) * scale_back if band else 0
            need = 60 if portrait else 0.05 * h
            st_subj = '⚠ 空场' if ratio < 0.10 else ('✔ 达标' if ratio >= 0.25 else '△ 偏小(<25%)')
            st_cap = (f'字幕 {cap:.0f}px ({"✔" if cap >= need * 0.9 else f"⚠ <{need:.0f}px"})' if cap > 0 else '无字幕') if band else ''
            print(f'{os.path.basename(p):<28} {w}×{h}  主体 {ratio * 100:4.1f}% ({st_subj})  {st_cap}')
        return

    path = a[0]
    w, h, dur = probe(path)
    step = float(opt(a, 'step', 0.25))
    t0, t1 = float(opt(a, 'from', 0)), float(opt(a, 'to', dur))
    portrait = h > w
    scale_back = w / W          # 分析像素 → 原片像素
    ts, subj, caps = [], [], []
    for t, g in frames(path, t0, t1, step, w, h):
        m = detail_mask(g)
        body = m.copy()
        if band: body[int(band[0] * m.shape[0]):int(band[1] * m.shape[0])] = False   # 主体不算字幕
        sc, _ = subject_scale(body)
        ts.append(round(t, 2)); subj.append(sc * scale_back / h)
        caps.append(caption_height(g, m, band) * scale_back if band else 0)
    if not ts:
        sys.exit('没取到帧')
    subj_a = np.array(subj)
    print(f'{path}  {w}×{h}  {t0:.1f}–{t1:.1f}s  每 {step}s 采样，共 {len(ts)} 帧')
    print(f'主体尺度（占帧高）：中位数 {np.median(subj_a) * 100:.0f}%  ·  25 分位 {np.percentile(subj_a, 25) * 100:.0f}%  ·  ≥25% 的帧占 {np.mean(subj_a >= 0.25) * 100:.0f}%')
    sev = spans(ts, [s < 0.07 for s in subj], step, 1.5)
    mid = [s for s in spans(ts, [s < 0.10 for s in subj], step, 1.5) if not any(x[0] <= s[0] and s[1] <= x[1] for x in sev)]
    for lvl, ss in (('严重', sev), ('中', mid)):
        for s0, s1 in ss:
            print(f'  ⚠ 空场（{lvl}）{s0:.2f}–{s1:.2f}s（{s1 - s0:.1f}s）：最大物体不到帧高的 {7 if lvl == "严重" else 10}%')
    if not sev and not mid:
        print('  ✔ 没有超过 1.5 秒的空场')
    if band:
        need, aux = (60, 36) if portrait else (0.05 * h, 0.03 * h)   # 竖屏 1080 宽：缩到 480 宽约 27px 才算手机上看得清
        with_text = [(t, c) for t, c in zip(ts, caps) if c > 0]
        if with_text:
            cs = np.array([c for _, c in with_text])
            print(f'字幕字高：中位数 {np.median(cs):.0f}px、最小 {cs.min():.0f}px（要求 ≥ {need:.0f}px，{"竖屏按缩到 480 宽仍可读" if portrait else "5% 帧高"}）')
            small = [t for t, c in with_text if c < need * 0.9]
            if small:
                print(f'  ⚠ 字幕偏小的采样点 {len(small)} 个，例如 {", ".join(f"{t:.2f}s" for t in small[:8])}（抽这些帧看：是字幕太小，还是带里只有小字/装饰）')
            else:
                print('  ✔ 字幕字高达标')
        else:
            print('字幕字高：字幕带里没检测到文字（字幕不在这个位置？用 --sub 指定）')
    if '--csv' in a:
        with open(opt(a, 'csv'), 'w', encoding='utf-8') as f:
            f.write('t,subject_ratio,caption_px\n')
            for t, s, c in zip(ts, subj, caps): f.write(f'{t},{s:.4f},{c:.0f}\n')


if __name__ == '__main__':
    main()
