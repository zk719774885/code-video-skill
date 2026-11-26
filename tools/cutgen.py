"""白底贴纸保白边抠图（不依赖 rembg / 大模型）：
从图片四边泛洪「与边缘背景色 LAB 距离 < tol」的连通区域作为透明背景，完整保留生图自带的白色贴纸描边，
同时填平角色内部封闭白区（白袍、眼白、纸扇不会被误吃）。

用法：
  单张：python -X utf8 <技能目录>/tools/cutgen.py role.png --out assets/cut/role.png
  批量：python -X utf8 <技能目录>/tools/cutgen.py "assets/gen/**/*.png" --out assets/cut --prefix g_
  选项：--tol 7（LAB 色差阈值，默认 7）  --erode 1（边缘轻微内收去灰圈像素数，默认 1）
        --keep-all（保留多个分离前景块，默认只留最大连通块）  --no-crop（不裁掉四周透明留白）
"""
import glob, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

IMG_EXTS = {'.png', '.jpg', '.jpeg', '.webp'}


def opt(a, k, d=None):
    return a[a.index('--' + k) + 1] if '--' + k in a else d


def rgb_to_lab_approx(rgb):
    """纯 numpy 的 sRGB -> CIE LAB 转换（无需装 opencv 也能跑，中文路径安全）。"""
    x = rgb.astype(np.float32) / 255.0
    lin = np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)
    M = np.array([
        [0.4124564, 0.3575761, 0.1804375],
        [0.2126729, 0.7151522, 0.0721750],
        [0.0193339, 0.1191920, 0.9503041],
    ], dtype=np.float32)
    xyz = lin @ M.T
    xyz /= np.array([0.95047, 1.00000, 1.08883], dtype=np.float32)
    f = np.where(xyz > 0.008856, np.cbrt(np.maximum(xyz, 1e-9)), 7.787 * xyz + 16.0 / 116.0)
    L = (116.0 * f[..., 1] - 16.0) * (255.0 / 100.0)
    a = 500.0 * (f[..., 0] - f[..., 1]) + 128.0
    b = 200.0 * (f[..., 1] - f[..., 2]) + 128.0
    return np.stack([L, a, b], axis=-1)


def cutout_sticker(im_rgb, tol=7.0, erode_px=1, keep_all=False, crop=True):
    lab = rgb_to_lab_approx(im_rgb)
    edge_samples = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]], axis=0)
    bg = np.median(edge_samples, axis=0)
    d = np.abs(lab - bg).sum(axis=2)
    near = d < tol
    comp, _ = ndi.label(near)
    border_ids = set(np.unique(np.concatenate([comp[0], comp[-1], comp[:, 0], comp[:, -1]]))) - {0}
    fg = ~np.isin(comp, list(border_ids))

    if not keep_all:
        fg_lab, n_fg = ndi.label(fg)
        if n_fg > 1:
            sizes = ndi.sum(fg, fg_lab, index=range(1, n_fg + 1))
            fg = fg_lab == (1 + int(np.argmax(sizes)))

    fg = ndi.binary_fill_holes(fg)
    if erode_px > 0:
        fg = ndi.binary_erosion(fg, structure=np.ones((3, 3), dtype=bool), iterations=erode_px)
    alpha = ndi.gaussian_filter(fg.astype(np.float32) * 255.0, sigma=0.85)
    alpha = np.clip(alpha, 0, 255).astype(np.uint8)
    out = Image.fromarray(np.dstack([im_rgb, alpha]))
    if crop and out.getbbox():
        out = out.crop(out.getbbox())
    return out


def collect_inputs(spec):
    if os.path.isdir(spec):
        return sorted(os.path.join(dp, f) for dp, _, fs in os.walk(spec) for f in fs if os.path.splitext(f)[1].lower() in IMG_EXTS)
    if any(c in spec for c in '*?['):
        return sorted(p for p in glob.glob(spec, recursive=True) if os.path.splitext(p)[1].lower() in IMG_EXTS)
    return [spec] if os.path.isfile(spec) else []


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    a = sys.argv[1:]
    if not a or a[0] in ('-h', '--help'):
        print(__doc__); return
    files = collect_inputs(a[0])
    if not files:
        sys.exit(f'未找到输入图片：{a[0]}')
    out_arg = opt(a, 'out', 'assets/cut')
    tol = float(opt(a, 'tol', 7))
    erode_px = int(opt(a, 'erode', 1))
    prefix = opt(a, 'prefix', '')
    keep_all = '--keep-all' in a
    crop = '--no-crop' not in a

    single_file_out = len(files) == 1 and os.path.splitext(out_arg)[1].lower() == '.png'
    if not single_file_out:
        os.makedirs(out_arg, exist_ok=True)

    seen_names = set()
    for f in files:
        im = np.asarray(Image.open(f).convert('RGB'))
        cut = cutout_sticker(im, tol=tol, erode_px=erode_px, keep_all=keep_all, crop=crop)
        if single_file_out:
            os.makedirs(os.path.dirname(os.path.abspath(out_arg)), exist_ok=True)
            dst = out_arg
        else:
            stem = os.path.splitext(os.path.basename(f))[0]
            parent = os.path.basename(os.path.dirname(f))
            name = f'{prefix}{parent if stem in ("0", "00", "image", "out") and parent else stem}'
            if name in seen_names:
                name = f'{prefix}{parent}_{stem}'
            seen_names.add(name)
            dst = os.path.join(out_arg, name + '.png')
        cut.save(dst)
        print(f'✔ {dst}  {cut.size[0]}×{cut.size[1]}')


if __name__ == '__main__':
    main()
