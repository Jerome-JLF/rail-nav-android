# -*- coding: utf-8 -*-
"""
把 classes.dex 和 assets 目录写进 aapt2 链接出来的 apk。

为什么要自己写 assets：Windows 上的 aapt2 用 `-A assets` 打包子目录时，
会把 zip 里的文件名写成反斜杠（`assets\\fonts.css`），Android 运行时按正斜杠找，
结果所有子目录资源都读不到。这里由脚本按正斜杠逐个写入，路径可控。

用法：python package_apk.py <base.apk> <classes.dex> <assets_dir> <out.apk>
"""
import sys, os, zipfile, shutil

base, dex, assets_dir, out = sys.argv[1:5]

if os.path.exists(out):
    os.remove(out)
shutil.copyfile(base, out)

added = 0
with zipfile.ZipFile(out, "a", zipfile.ZIP_DEFLATED) as z:
    have = set(z.namelist())
    if "classes.dex" in have:
        raise SystemExit("apk 里已经有 classes.dex 了")
    z.write(dex, "classes.dex")
    added += 1

    for root, _dirs, files in os.walk(assets_dir):
        for f in files:
            full = os.path.join(root, f)
            rel = os.path.relpath(full, assets_dir).replace("\\", "/")
            arc = "assets/" + rel
            if arc in have:
                continue
            z.write(full, arc)
            added += 1

# 校验：每个条目都能读出来，且名字里不能有反斜杠
with zipfile.ZipFile(out) as z:
    names = z.namelist()
    bad = [n for n in names if "\\" in n]
    if bad:
        raise SystemExit("仍有反斜杠路径：%s" % bad[:3])
    for n in names:
        try:
            z.read(n)
        except Exception as e:
            raise SystemExit("条目读不出来 %s：%s" % (n, e))
print("entries=%d  newly_added=%d  all_readable=OK" % (len(names), added))
