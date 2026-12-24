"""Android (bionic) icin salt okunur ozellik alani uretir: /dev/__properties__ tek dosya bicimi."""
import struct, gzip, base64, sys
class Alan:
    def __init__(s): s.d = bytearray(20)
    def al(s, n): o = len(s.d); s.d += bytes((n + 3) // 4 * 4); return o
    def dugum(s, ust, ad):  # ust.children altindaki ikili agacta bul/ekle
        ref = ust + 16
        while True:
            o = struct.unpack_from("<I", s.d, ref)[0]
            if not o:
                o = s.al(20 + len(ad) + 1); struct.pack_into("<I", s.d, o, len(ad)); s.d[o+20:o+20+len(ad)] = ad; struct.pack_into("<I", s.d, ref, o); return o
            n = struct.unpack_from("<I", s.d, o)[0]; m = bytes(s.d[o+20:o+20+n]); a, b = (len(ad), ad), (n, m)
            if a == b: return o
            ref = o + (8 if a < b else 12)
    def ekle(s, ad, deger):
        c = 0
        for p in ad.split("."): c = s.dugum(c, p.encode())
        v = deger.encode(); o = s.al(96 + len(ad) + 1); struct.pack_into("<I", s.d, o, len(v) << 24); s.d[o+4:o+4+len(v)] = v; s.d[o+96:o+96+len(ad)] = ad.encode(); struct.pack_into("<I", s.d, c + 4, o)
    def dosya(s): return (struct.pack("<IIII", len(s.d), 0, 0x504f5250, 0xfc6ed0ab) + bytes(112) + bytes(s.d)).ljust(131072, b"\0")
a = Alan()
for l in sys.argv[1:]: a.ekle(*l.split("=", 1))
print(base64.b64encode(gzip.compress(a.dosya(), 9, mtime=0)).decode())
