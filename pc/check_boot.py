"""Checks a boot image BEFORE it is written to the phone. Reads files on the PC only.
Imaji telefona yazmadan ONCE denetler. Yalnizca bilgisayardaki dosyalari okur.

  python check_boot.py --image boot_linux.img --recovery recovery.img --boot boot.img --dtbo dtbo.img
"""
import argparse, lzma, struct, sys

ap = argparse.ArgumentParser()
for a in ("image", "recovery", "boot", "dtbo"):
    ap.add_argument("--" + a, required=True)
A = ap.parse_args()
rd = lambda n: open(n, "rb").read()
PAGE = 2048
up = lambda x: (x + PAGE - 1) // PAGE * PAGE
u32 = lambda b, o: struct.unpack_from("<I", b, o)[0]


def fdt(d):
    """Flattened device tree -> {node path: {property: value}}"""
    _, _, os_, ostr, _, _, _, _, _, sst = struct.unpack_from(">10I", d, 0)
    p, path, R = os_, [], {}
    while p < os_ + sst:
        t = struct.unpack_from(">I", d, p)[0]
        p += 4
        if t == 1:
            e = d.index(b"\0", p)
            path.append(d[p:e].decode())
            R.setdefault("/".join(path), {})
            p = (e + 4) // 4 * 4
        elif t == 2:
            path.pop()
        elif t == 3:
            l, n = struct.unpack_from(">II", d, p)
            name = d[ostr + n:d.index(b"\0", ostr + n)].decode()
            R["/".join(path)][name] = d[p + 8:p + 8 + l]
            p = (p + 8 + l + 3) // 4 * 4
        elif t == 9:
            break
    return R


def fdts(b):
    i = b.find(b"\xd0\x0d\xfe\xed")
    while i >= 0:
        n = struct.unpack_from(">I", b, i + 4)[0]
        yield b[i:i + n]
        i = b.find(b"\xd0\x0d\xfe\xed", i + max(n, 4))


im, rec, old, dtbo = rd(A.image), rd(A.recovery), rd(A.boot), rd(A.dtbo)
res = []
sys.excepthook = lambda t, e, tb: (print(f"FAIL  image could not be parsed: {t.__name__}: {e}\n\nRESULT: DO NOT FLASH"), sys.stdout.flush())


def ck(name, ok):
    res.append(bool(ok))
    print(("PASS  " if ok else "FAIL  ") + name)


ks, rs, ds = u32(im, 8), u32(im, 16), u32(im, 1648)
ck("boot header v2, page 2048", im[:8] == b"ANDROID!" and u32(im, 40) == 2 and u32(im, 36) == PAGE)
ck("load addresses identical to stock recovery", im[12:16] + im[20:44] == rec[12:16] + rec[20:44] and im[1652:1660] == rec[1652:1660])
ck("kernel identical to stock recovery", im[PAGE:PAGE + ks] == rec[PAGE:PAGE + u32(rec, 8)])
o = PAGE + up(ks)
c = lzma.decompress(im[o:o + rs])
q, F = 0, {}
while c[q:q + 6] == b"070701":
    h = [int(c[q + 6 + i * 8:q + 14 + i * 8], 16) for i in range(13)]
    n = c[q + 110:q + 110 + h[11] - 1].decode()
    q = (q + 110 + h[11] + 3) // 4 * 4
    F[n] = (h[1], c[q:q + h[6]])
    q = (q + h[6] + 3) // 4 * 4
ck("ramdisk unpacks and is complete", "TRAILER!!!" in F)
ck("/init is executable with unix line endings", F["init"][0] == 0o100755 and b"\r" not in F["init"][1] and F["init"][1].startswith(b"#!/bin/busybox sh\n"))
bb = F["bin/busybox"][1]
ck("busybox is arm64 and its loader is present", bb[:4] == b"\x7fELF" and struct.unpack_from("<H", bb, 18)[0] == 183 and "lib/ld-musl-aarch64.so.1" in F)
d = o + up(rs)
ro = PAGE + up(u32(rec, 8)) + up(u32(rec, 16)) + up(u32(rec, 1632))
ck("dtb identical to stock recovery", im[d:d + ds] == rec[ro:ro + u32(rec, 1648)])
org, vo, vs = struct.unpack(">QQQ", im[-52:-28])
ck(f"image fits the size the bootloader reads ({d + up(ds)} <= {org})", d + up(ds) <= org)
ck("AVB block and footer in the same place as before", im[vo:vo + vs] == old[vo:vo + vs] and im[-64:] == old[-64:])
ck("size is exactly the boot partition (32 MB)", len(im) == 0x2000000 == len(old))
ck("log area used by /init (24-28 MB) is empty and clear of the AVB block", not any(im[0x1800000:0x1C00000]) and vo + vs <= 0x1800000)

# The bug that stopped our first kernel: dtbo needs labels that the dtb must export in __symbols__
sym = fdt(next(fdts(im[d:d + ds]))).get("/__symbols__") or {}
need = [fdt(x).get("/__fixups__", {}) for x in fdts(dtbo)]
miss = [len([k for k in f if k not in sym]) for f in need if f]
print("      dtbo overlays:", len(need), "| labels missing in dtb per overlay:", miss)
ck("at least one dtbo overlay can be merged into the dtb", 0 in miss)
print("\nRESULT:", "all passed" if all(res) else "DO NOT FLASH", f"({sum(res)}/{len(res)})")
sys.exit(0 if all(res) else 1)
