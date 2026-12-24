"""Builds a boot image for the Oppo Reno 2Z: the phone's OWN stock kernel + dtb (taken from its
recovery partition) and a small Alpine busybox initramfs. Touches only files on the PC.

Telefonun KENDI recovery bolumundeki kernel ve dtb ile kucuk bir Alpine initramfs'ini birlestirir.
Yalnizca bilgisayardaki dosyalarla calisir, telefona bir sey yazmaz.

  python build_boot.py --recovery recovery.img --boot boot.img \
      --rootfs alpine-minirootfs-3.25.1-aarch64.tar.gz --init ../phone/boot/init --out boot_linux.img
"""
import argparse, hashlib, lzma, struct, tarfile

ap = argparse.ArgumentParser()
for a in ("recovery", "boot", "rootfs", "init", "out"):
    ap.add_argument("--" + a, required=True)
A = ap.parse_args()
PAGE = 2048
up = lambda x: (x + PAGE - 1) // PAGE * PAGE

# --- initramfs (cpio newc, xz with crc32: the only check the kernel's xz decoder accepts)
t = tarfile.open(A.rootfs)
al = lambda n: t.extractfile("./" + n).read()
ino, c = 0, bytearray()


def add(name, mode, data=b"", rmaj=0, rmin=0):
    global ino
    ino += 1
    n = name.encode() + b"\0"
    h = b"070701" + b"".join(b"%08X" % x for x in (ino, mode, 0, 0, 1, 0, len(data), 0, 0, rmaj, rmin, len(n), 0))
    c.extend(h + n)
    c.extend(b"\0" * (-len(c) % 4))
    c.extend(data)
    c.extend(b"\0" * (-len(c) % 4))


for d in "bin sbin lib dev proc sys config run tmp root mnt usr usr/bin usr/sbin etc".split():
    add(d, 0o40755)
add("dev/console", 0o20600, b"", 5, 1)
add("dev/null", 0o20666, b"", 1, 3)
add("dev/kmsg", 0o20644, b"", 1, 11)
add("bin/busybox", 0o100755, al("bin/busybox"))
add("lib/ld-musl-aarch64.so.1", 0o100755, al("lib/ld-musl-aarch64.so.1"))
add("lib/libc.musl-aarch64.so.1", 0o120777, b"ld-musl-aarch64.so.1")
add("bin/sh", 0o120777, b"/bin/busybox")
add("etc/passwd", 0o100644, b"root:x:0:0:root:/root:/bin/sh\n")
add("etc/alpine-release", 0o100644, al("etc/alpine-release"))
add("init", 0o100755, open(A.init, "rb").read().replace(b"\r\n", b"\n"))
add("TRAILER!!!", 0)
c.extend(b"\0" * (-len(c) % 512))
rd = lzma.compress(bytes(c), format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32,
                   filters=[{"id": lzma.FILTER_LZMA2, "preset": 9 | lzma.PRESET_EXTREME, "dict_size": 1 << 21}])

# --- stock kernel + dtb from recovery (boot image header v2)
r = open(A.recovery, "rb").read()
old = open(A.boot, "rb").read()
for n, b in (("recovery", r), ("boot", old)):
    assert b[:8] == b"ANDROID!" and struct.unpack_from("<I", b, 40)[0] == 2, n + ": not a v2 boot image"
assert old[-64:-60] == b"AVBf", "boot.img must be a full partition dump that ends with an AVB footer"
ks, rs, rdt, ds = (struct.unpack_from("<I", r, o)[0] for o in (8, 16, 1632, 1648))
k = r[PAGE:PAGE + ks]
o = PAGE + up(ks) + up(rs) + up(rdt)
dtb = r[o:o + ds]
assert dtb[:4] == bytes.fromhex("d7b7ab1e"), "dtb table not found in recovery"
h = bytearray(r[:PAGE])
struct.pack_into("<I", h, 16, len(rd))
h[44:48] = old[44:48]
struct.pack_into("<IQ", h, 1632, 0, 0)
cmd = b"bootopt=64S3,32N2,64N2 buildvariant=user loglevel=8 panic=5 printk.devkmsg=on"
h[64:576] = cmd.ljust(512, b"\0")
h[608:1632] = bytes(1024)
s = hashlib.sha1()
for b in (k, rd, b"", b"", dtb):
    s.update(b)
    s.update(struct.pack("<I", len(b)))
h[576:608] = s.digest().ljust(32, b"\0")
img = bytes(h) + b"".join(x.ljust(up(len(x)), b"\0") for x in (k, rd, dtb))

# --- keep the old AVB block at the same offset: the bootloader reads only up to the size stored in the footer.
#     The signature will NOT match, so this only boots on an unlocked bootloader.
org, vo, vs = struct.unpack(">QQQ", old[-52:-28])
assert len(img) <= org, f"image is {len(img)} bytes, bootloader reads only {org}"
full = bytearray(len(old))
full[:len(img)] = img
full[vo:vo + vs] = old[vo:vo + vs]
full[-64:] = old[-64:]
open(A.out, "wb").write(full)
print(f"{A.out}: {len(full)} bytes, free space {org - len(img)}, sha256 {hashlib.sha256(full).hexdigest()}")
