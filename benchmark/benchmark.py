"""Monolit va modernizatsiya qilingan (monolit + mikroservis) variantlarni taqqoslash.

Ishga tushirish (loyiha ildizidan):
    pip install waitress psutil requests
    python benchmark/benchmark.py [--n 300] [--concurrency 10]

Skript uchta jarayonni ishga tushiradi (waitress WSGI server):
  * monolit, CONFLICT_MODE=local   (asl monolit)            -> :5111
  * to'qnashuv mikroservisi                                  -> :8111
  * monolit, CONFLICT_MODE=remote  (modernizatsiya qilingan) -> :5112
va ikki endpointga so'rovlar yuborib javob vaqti, o'tkazuvchanlik (RPS),
xotira (RSS) va CPU vaqtini o'lchaydi:
  * GET  /api/toqnashuvlar      — butun jadvalni tekshirish (scan)
  * POST /api/darslar/tekshirish — bitta yangi darsni tekshirish (check)
"""
import argparse
import json
import os
import statistics
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import psutil
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent
API_KEY = "bench-kalit"


def start(name, cwd, port, target, env_extra):
    env = {**os.environ, "SEED_DEMO": "1", "CONFLICT_API_KEY": API_KEY, **env_extra}
    args = [sys.executable, "-m", "waitress", f"--listen=127.0.0.1:{port}", "--threads=8"]
    args += ["--call", target] if target.endswith("create_app") else [target]
    proc = subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            if requests.get(url + "/health", timeout=1).ok:
                return {"name": name, "proc": proc, "url": url}
        except requests.RequestException:
            time.sleep(0.2)
    proc.kill()
    raise RuntimeError(f"{name} ishga tushmadi")


def pct(values, p):
    values = sorted(values)
    k = max(0, min(len(values) - 1, round(p / 100 * (len(values) - 1))))
    return values[k]


CHECK_BODY = {"fan_id": 3, "oqituvchi_id": 2, "auditoriya_id": 1, "guruh": "KI-21", "kun": 1, "juftlik": 1,
              "hafta": "har", "dars_turi": "amaliy", "talabalar_soni": 25}


def request_fn(kind):
    if kind == "scan":
        return lambda s, url: s.get(url + "/api/toqnashuvlar")
    return lambda s, url: s.post(url + "/api/darslar/tekshirish", json=CHECK_BODY)


def load(url, n, concurrency, kind):
    session = requests.Session()
    call = request_fn(kind)
    for _ in range(20):  # isitish (warm-up)
        call(session, url).raise_for_status()

    lat = []
    for _ in range(n):  # ketma-ket so'rovlar -> javob vaqti
        t = time.perf_counter()
        r = call(session, url)
        lat.append((time.perf_counter() - t) * 1000)
        r.raise_for_status()

    def one(_):
        return call(requests, url).status_code

    t = time.perf_counter()  # parallel so'rovlar -> o'tkazuvchanlik
    with ThreadPoolExecutor(concurrency) as ex:
        codes = list(ex.map(one, range(n)))
    elapsed = time.perf_counter() - t
    return {
        "avg_ms": round(statistics.mean(lat), 2), "p50_ms": round(pct(lat, 50), 2),
        "p95_ms": round(pct(lat, 95), 2), "max_ms": round(max(lat), 2),
        "rps": round(n / elapsed, 1), "errors": sum(c != 200 for c in codes),
    }


def usage(procs):
    rss = cpu = 0.0
    for s in procs:
        p = psutil.Process(s["proc"].pid)
        for q in [p] + p.children(recursive=True):
            rss += q.memory_info().rss
            t = q.cpu_times()
            cpu += t.user + t.system
    return round(rss / 2**20, 1), round(cpu, 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=300)
    ap.add_argument("--concurrency", type=int, default=10)
    a = ap.parse_args()

    for f in OUT.glob("bench_*.db"):
        f.unlink()
    db = lambda name: f"sqlite:///{(OUT / name).as_posix()}"  # noqa: E731

    svc = start("conflict-service", ROOT / "conflict-service", 8111, "app:app", {})
    mono_local = start("monolit (local)", ROOT / "monolith", 5111, "app:create_app",
                       {"CONFLICT_MODE": "local", "DATABASE_URL": db("bench_local.db")})
    mono_remote = start("monolit (remote)", ROOT / "monolith", 5112, "app:create_app",
                        {"CONFLICT_MODE": "remote", "CONFLICT_SERVICE_URL": svc["url"],
                         "CONFLICT_FALLBACK": "0", "DATABASE_URL": db("bench_remote.db")})
    results = {}
    try:
        for kind in ("scan", "check"):
            res = {}
            cpu0 = usage([mono_local])[1]
            res["monolit"] = load(mono_local["url"], a.n, a.concurrency, kind)
            res["monolit"]["rss_mb"], cpu1 = usage([mono_local])
            res["monolit"]["cpu_s"] = round(cpu1 - cpu0, 2)
            res["monolit"]["processes"] = 1

            cpu0 = usage([mono_remote, svc])[1]
            res["mikroservis"] = load(mono_remote["url"], a.n, a.concurrency, kind)
            res["mikroservis"]["rss_mb"], cpu1 = usage([mono_remote, svc])
            res["mikroservis"]["cpu_s"] = round(cpu1 - cpu0, 2)
            res["mikroservis"]["processes"] = 2
            results[kind] = res

        # Servisning o'zi (tarmoq + tekshiruv, BD siz): monolit yuboradigan haqiqiy jadval bilan
        lessons = requests.get(mono_local["url"] + "/api/darslar").json()
        body = {"lessons": [{"id": d["id"], "kun": d["kun"], "juftlik": d["juftlik"], "hafta": d["hafta"],
                             "oqituvchi_id": d["oqituvchi"]["id"], "auditoriya_id": d["auditoriya"]["id"],
                             "guruh": d["guruh"], "talabalar_soni": d["talabalar_soni"],
                             "sigim": d["auditoriya"]["sigim"]} for d in lessons]}
        s = requests.Session()
        lat = []
        for _ in range(a.n):
            t = time.perf_counter()
            s.post(svc["url"] + "/api/v1/conflicts/scan", json=body, headers={"X-API-Key": API_KEY})
            lat.append((time.perf_counter() - t) * 1000)
        results["servis_toglridan"] = {"avg_ms": round(statistics.mean(lat), 2), "p95_ms": round(pct(lat, 95), 2),
                                       "lessons": len(lessons)}
    finally:
        for s_ in (svc, mono_local, mono_remote):
            s_["proc"].kill()

    meta = {"n": a.n, "concurrency": a.concurrency, "python": sys.version.split()[0],
            "platform": sys.platform, "cpu_count": psutil.cpu_count()}
    (OUT / "natijalar.json").write_text(json.dumps({"meta": meta, **results}, indent=2, ensure_ascii=False),
                                        encoding="utf-8")

    rows = [("O‘rtacha javob vaqti, ms", "avg_ms"), ("Median (p50), ms", "p50_ms"), ("p95, ms", "p95_ms"),
            ("Maksimal, ms", "max_ms"), (f"O‘tkazuvchanlik, so‘rov/s ({a.concurrency} parallel)", "rps"),
            ("Xatolar", "errors"), ("Xotira (RSS), MB", "rss_mb"), ("CPU vaqti, s", "cpu_s"),
            ("Jarayonlar soni", "processes")]
    md = []
    titles = {"scan": "GET /api/toqnashuvlar — butun jadvalni tekshirish",
              "check": "POST /api/darslar/tekshirish — bitta darsni tekshirish"}
    for kind in ("scan", "check"):
        m, r = results[kind]["monolit"], results[kind]["mikroservis"]
        md += [f"### {titles[kind]}", "", "| Ko‘rsatkich | Monolit | Monolit + mikroservis | Farq |",
               "|---|---:|---:|---:|"]
        for title, k in rows:
            diff = f"{(r[k] - m[k]) / m[k] * 100:+.0f}%" if m[k] else "—"
            md.append(f"| {title} | {m[k]} | {r[k]} | {diff} |")
        md.append("")
    sv = results["servis_toglridan"]
    md.append(f"Mikroservisga to‘g‘ridan-to‘g‘ri so‘rov (scan, {sv['lessons']} ta dars): o‘rtacha {sv['avg_ms']} ms, "
              f"p95 {sv['p95_ms']} ms.")
    md.append(f"\nSharoit: {a.n} ta so‘rov, Python {meta['python']}, {meta['platform']}, {meta['cpu_count']} CPU.")
    (OUT / "natijalar.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
