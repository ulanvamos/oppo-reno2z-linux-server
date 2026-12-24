"""Downloads the few Alpine packages the phone needs BEFORE it has internet (Wi-Fi tools, SSH server) with
their dependencies, and packs them with the Alpine root into one tar.

Telefonun interneti yokken gereken birkac Alpine paketini bagimliliklariyla indirir ve tek tar yapar.

  python fetch_apks.py alpine-minirootfs-3.25.1-aarch64.tar.gz paket.tar
"""
import io, re, sys, tarfile, urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT, OUT = sys.argv[1], sys.argv[2]
WANT = ["iw", "wpa_supplicant", "openssh-server", "wireless-regdb"]
db = tarfile.open(ROOT)
ver = db.extractfile("./etc/alpine-release").read().decode().strip()
BASE = "https://dl-cdn.alpinelinux.org/alpine/v%s/" % ".".join(ver.split(".")[:2])
get = lambda u: urllib.request.urlopen(BASE + u, timeout=60).read()
name = lambda x: re.split(r"[=<>~]", x)[0]

P, S = {}, {}
for repo in ("main", "community"):
    idx = tarfile.open(fileobj=io.BytesIO(get(f"{repo}/aarch64/APKINDEX.tar.gz"))).extractfile("APKINDEX").read().decode()
    for blk in idx.split("\n\n"):
        d = dict(l.split(":", 1) for l in blk.split("\n") if ":" in l)
        if "P" not in d:
            continue
        d["repo"] = repo
        P[d["P"]] = d
        S.setdefault(d["P"], d["P"])
        for x in d.get("p", "").split():
            S.setdefault(name(x), d["P"])

inst = next(m for m in db.getnames() if m.endswith("apk/db/installed"))
have = {l[2:] for l in db.extractfile(inst).read().decode().split("\n") if l.startswith("P:")}
todo, q = [], list(WANT)
while q:
    a = S.get(name(q.pop()))
    if not a or a in have or a in todo:
        continue
    todo.append(a)
    q += [x for x in P[a].get("D", "").split() if not x.startswith("!")]


def fetch(a):
    f = f"{a}-{P[a]['V']}.apk"
    b = get(f"{P[a]['repo']}/aarch64/{f}")
    assert len(b) == int(P[a]["S"]), f + ": size does not match the index"
    return f, b


with ThreadPoolExecutor(6) as e:
    files = sorted(e.map(fetch, todo))
with tarfile.open(OUT, "w") as o:
    for f, b in files:
        i = tarfile.TarInfo("apk/" + f)
        i.size = len(b)
        o.addfile(i, io.BytesIO(b))
    o.add(ROOT, "kok.tar.gz")
print(f"{OUT}: {len(files)} packages, {sum(len(b) for _, b in files) / 1048576:.1f} MB:", ", ".join(f for f, _ in files))
