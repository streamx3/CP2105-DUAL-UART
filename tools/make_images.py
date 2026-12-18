"""Render the board images shown in the README: 3D views of each board from the top, the bottom and an angle.

  KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3
  $KPY tools/make_images.py [cp2105-usbc-v0.1 cp2105-gh4-v0.1]

Writes <board>/images/<board>-{top,bottom,angle}.png. Each view is raytraced by kicad-cli (KiCad 10's 3D models,
plus the USB-C receptacle from lib/cp2105.3dshapes) on a canvas twice the output width, then cropped to the board
with a small transparent margin and scaled down, which anti-aliases it. Basic render quality: no floor or shadow,
so the transparent background reads on light and dark pages alike. All views are orthographic, so an unchanged
board renders to identical files. kicad-cli renders a part whose model file is missing without it and without an
error, so every model path is checked first. Run it after the last board change, like make_fab.sh.
"""
import os, re, sys, subprocess, tempfile
import pcbnew
import wx

KCLI = "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"
MODELS = "/Applications/KiCad/KiCad.app/Contents/SharedSupport/3dmodels"
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BOARDS = sys.argv[1:] or ["cp2105-usbc-v0.1", "cp2105-gh4-v0.1"]
VIEWS = {
    "top": ["--side", "top"],
    "bottom": ["--side", "bottom"],
    "angle": ["--rotate", "-40,0,-30", "--zoom", "0.9"],
}
OUT_W = 1600                                     # final width, px
SS = 2                                           # canvas width = SS x OUT_W
MARGIN = 0.02                                    # transparent margin round the board, fraction of the width


def check_models(pcb):
    """every 3D model the board names must exist (variables: KIPRJMOD, KICAD10_3DMODEL_DIR)"""
    env = {"KIPRJMOD": os.path.dirname(pcb), "KICAD10_3DMODEL_DIR": MODELS}
    missing = []
    for fp in pcbnew.LoadBoard(pcb).GetFootprints():
        for m in fp.Models():
            if not m.m_Show:
                continue
            path = re.sub(r"\$\{(\w+)\}", lambda g: env.get(g.group(1), g.group(0)), m.m_Filename)
            if not os.path.isfile(os.path.normpath(path)):
                missing.append("%s: %s" % (fp.GetReference(), m.m_Filename))
    if missing:
        sys.exit("missing 3D models in %s:\n  %s" % (pcb, "\n  ".join(missing)))


def render(pcb, view, out):
    cmd = [KCLI, "pcb", "render", "--quality", "basic", "--use-board-stackup-colors", "--background", "transparent",
           "-w", str(OUT_W * SS), "-h", str(OUT_W * SS * 3 // 4), "-o", out] + VIEWS[view] + [pcb]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode or not os.path.exists(out):
        sys.exit("render failed: %s\n%s" % (" ".join(cmd), r.stdout[-2000:]))


def crop_scale(src, dst):
    img = wx.Image(src, wx.BITMAP_TYPE_PNG)
    if not (img.IsOk() and img.HasAlpha()):
        sys.exit("cannot read %s (or it has no alpha)" % src)
    w, h = img.GetWidth(), img.GetHeight()
    a = bytes(img.GetAlphaBuffer())
    rows = [y for y in range(h) if a[y * w:(y + 1) * w].strip(b"\0")]
    if not rows:
        sys.exit("empty render: %s" % src)
    x0, x1 = w, 0
    for y in rows:
        row = a[y * w:(y + 1) * w]
        x0 = min(x0, len(row) - len(row.lstrip(b"\0")))
        x1 = max(x1, len(row.rstrip(b"\0")))
    y0, y1 = rows[0], rows[-1] + 1
    m = int(MARGIN * (x1 - x0))
    x0, y0, x1, y1 = max(0, x0 - m), max(0, y0 - m), min(w, x1 + m), min(h, y1 + m)
    sub = img.GetSubImage(wx.Rect(x0, y0, x1 - x0, y1 - y0))
    k = OUT_W / (x1 - x0)
    sub = sub.Scale(OUT_W, max(1, round((y1 - y0) * k)), wx.IMAGE_QUALITY_HIGH)
    sub.SetOption(wx.IMAGE_OPTION_PNG_COMPRESSION_LEVEL, 9)
    if not sub.SaveFile(dst, wx.BITMAP_TYPE_PNG):
        sys.exit("cannot write %s" % dst)
    return sub.GetWidth(), sub.GetHeight()


app = wx.App(False)
with tempfile.TemporaryDirectory() as tmp:
    for brd in BOARDS:
        pcb = os.path.join(REPO, brd, brd + ".kicad_pcb")
        check_models(pcb)
        outdir = os.path.join(REPO, brd, "images")
        os.makedirs(outdir, exist_ok=True)
        for view in VIEWS:
            raw = os.path.join(tmp, "%s-%s.png" % (brd, view))
            render(pcb, view, raw)
            dst = os.path.join(outdir, "%s-%s.png" % (brd, view))
            print("%s  %dx%d" % (os.path.relpath(dst, REPO), *crop_scale(raw, dst)))
