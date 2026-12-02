#!/usr/bin/env python3
"""Daily collector for khepri-revisjon. Method: adr/KRV-0002. Standard library only.

Saves every response body unchanged (gzipped). Never logs the API key or a URL that holds it.
"""
import argparse
import calendar
import csv
import fcntl
import gzip
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

HOME = os.path.expanduser("~")
DATA = os.path.join(HOME, "khepri-revisjon-data")
VOLUME = "/Volumes/Vault"
MIRROR = os.path.join(VOLUME, "khepri-revisjon-data")
KEYFILE = os.path.join(HOME, ".config/khepri/entsoe.env")
OTS = "/opt/homebrew/bin/ots"
UA = "open-data-research/1.0"
ENTSOE = "https://web-api.tp.entsoe.eu/api"
ELHUB = "https://api.elhub.no/energy-data/v0/price-areas"
DC = ("https://data.elhub.no/download/consumption_datacenter_per_mba_day/"
      "consumption_datacenter_per_mba_day-all-no-0000-00-00.csv")
WINDOW_DAYS, PAUSE, RETRIES = 60, 5, 3
BACKOFF_5XX, BACKOFF_429, TIMEOUT, MAX_RUN = 20, 90, 120, 180 * 60
TRANSIENT = {500, 502, 503, 504, 599}
TRANSIENT_400 = (b"Timeout deadline", b"unexpected error occurred", b"I/O error")

EIC = {"NO1": "10YNO-1--------2", "NO2": "10YNO-2--------T", "NO3": "10YNO-3--------J",
       "NO4": "10YNO-4--------9", "NO5": "10Y1001A1001A48H", "SE1": "10Y1001A1001A44P",
       "SE2": "10Y1001A1001A45N", "SE3": "10Y1001A1001A46L", "SE4": "10Y1001A1001A47J",
       "DK1": "10YDK-1--------W", "DK2": "10YDK-2--------M", "FI": "10YFI-1--------U",
       "DE_LU": "10Y1001A1001A82H", "NL": "10YNL----------L", "GB": "10YGB----------A",
       "PL": "10YPL-AREA-----S", "LT": "10YLT-1001A0008Q", "EE": "10Y1001A1001A39I"}
ZONES = ["NO1", "NO2", "NO3", "NO4", "NO5", "SE1", "SE2", "SE3", "SE4", "DK1", "DK2", "FI"]
BORDERS = [tuple(b.split("-")) for b in (
    "NO1-NO2 NO1-NO3 NO1-NO5 NO1-SE3 NO2-NO5 NO2-DK1 NO2-DE_LU NO2-NL NO2-GB NO3-NO4 NO3-NO5 "
    "NO3-SE2 NO4-SE1 NO4-SE2 NO4-FI SE1-SE2 SE1-FI SE2-SE3 SE3-SE4 SE3-DK1 SE3-FI SE4-DK2 "
    "SE4-DE_LU SE4-PL SE4-LT DK1-DK2 DK1-DE_LU DK1-NL DK1-GB DK2-DE_LU FI-EE").split()]
ELHUB_SETS = ["PRODUCTION_PER_GROUP_MBA_HOUR", "CONSUMPTION_PER_GROUP_MBA_HOUR",
              "LOSS_PER_MBA_HOUR", "EXCHANGE_PER_MBA_HOUR"]


class RunTimeout(BaseException):
    """The whole run has used its time. Not an Exception, so no request handler swallows it."""


def _on_alarm(signum, frame):
    raise RunTimeout()


def chunks(start, end):
    """Split [start, end) at UTC month boundaries."""
    out, a = [], start
    while a < end:
        nxt = (a.replace(day=1, hour=0, minute=0)
               + timedelta(days=calendar.monthrange(a.year, a.month)[1]))
        b = min(nxt, end)
        out.append((a, b))
        a = b
    return out


def window(now):
    end = now.replace(minute=0, second=0, microsecond=0)
    start = end.replace(hour=0) - timedelta(days=WINDOW_DAYS)
    return start, end


def jobs(now):
    """(file stem, extension, source, base URL, parameters) for one run."""
    f = lambda t: t.strftime("%Y%m%d%H%M")
    parts = chunks(*window(now))
    out = []
    for a, b in parts:
        m, per = a.strftime("%Y-%m"), {"periodStart": f(a), "periodEnd": f(b)}
        for z in ZONES:
            out.append((f"A75_{z}_{m}", "xml", "entsoe", ENTSOE,
                        {"documentType": "A75", "processType": "A16", "in_Domain": EIC[z], **per}))
            out.append((f"A65_{z}_{m}", "xml", "entsoe", ENTSOE,
                        {"documentType": "A65", "processType": "A16",
                         "outBiddingZone_Domain": EIC[z], **per}))
        for p, q in BORDERS:
            for fra, til in ((p, q), (q, p)):
                out.append((f"A11_{fra}_to_{til}_{m}", "xml", "entsoe", ENTSOE,
                            {"documentType": "A11", "out_Domain": EIC[fra],
                             "in_Domain": EIC[til], **per}))
        # Elhub takes whole dates; the end date is exclusive, so the last piece ends tomorrow.
        e_end = b.date() if b.hour == 0 else b.date() + timedelta(days=1)
        for ds in ELHUB_SETS:
            out.append((f"elhub_{ds}_{m}", "json", "elhub", ELHUB,
                        {"dataset": ds, "startDate": a.date().isoformat(),
                         "endDate": e_end.isoformat()}))
    out.append(("elhub_consumption_datacenter_per_mba_day", "csv", "elhub-file", DC, {}))
    return out


def scrub(text, key):
    s = re.sub(r"https?://\S+", "[URL]", str(text))
    return s.replace(key, "[KEY]") if key else s


def read_key(path=KEYFILE):
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"\s*(?:export\s+)?ENTSOE_API_TOKEN\s*=\s*[\"']?([^\"'\s#]+)", line)
            if m:
                return m[1]
    raise SystemExit("no ENTSO-E key found")


def get(url, accept):
    """One request. Returns (status, body, error text). Never raises for HTTP errors."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read(), ""
    except urllib.error.HTTPError as e:
        try:
            return e.code, e.read(), ""
        except Exception as e2:
            return e.code, b"", type(e2).__name__
    except Exception as e:  # network errors: no status
        return 0, b"", type(e).__name__


def should_retry(status, body):
    """Seconds to wait before a new try, or None. Rules: DOK-03."""
    if status == 429:
        return BACKOFF_429
    if status in TRANSIENT or status == 0:
        return BACKOFF_5XX
    if status == 400 and any(t in body for t in TRANSIENT_400):
        return BACKOFF_5XX
    return None


def fetch(url, accept, deadline, getter=get, sleep=time.sleep):
    tries = 0
    while True:
        tries += 1
        status, body, err = getter(url, accept)
        wait = should_retry(status, body)
        if wait is None or tries > RETRIES or time.time() + wait > deadline:
            return status, body, err, tries
        sleep(wait)


def kind(source, status, body):
    if status != 200:
        return "error"
    if source == "entsoe" and b"Acknowledgement_MarketDocument" in body[:2000]:
        return "no-data" if b"<code>999</code>" in body else "acknowledgement"
    return "data"


def utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def stamp(folder):
    """Writes SHA256SUMS over the folder and stamps it. Returns a short result."""
    names = sorted(n for n in os.listdir(folder) if not n.startswith("SHA256SUMS"))
    p = os.path.join(folder, "SHA256SUMS")
    with open(p, "x", encoding="utf-8") as fh:
        for n in names:
            fh.write(f"{sha(os.path.join(folder, n))}  {n}\n")
    try:
        r = subprocess.run([OTS, "stamp", p], capture_output=True, timeout=120,
                           stdin=subprocess.DEVNULL)
        return "stamped" if r.returncode == 0 and os.path.exists(p + ".ots") else f"failed ({r.returncode})"
    except Exception as e:
        return f"failed ({type(e).__name__})"


def mirror():
    """Copies day folders that are not on the mirror. Returns a short result."""
    if not os.path.ismount(VOLUME):
        return "volume not mounted"
    try:
        if shutil.disk_usage(VOLUME).free < 1_000_000_000:
            return "less than 1 GB free"
        os.makedirs(MIRROR, exist_ok=True)
        n = 0
        for d in sorted(os.listdir(DATA)):
            src, dst = os.path.join(DATA, d), os.path.join(MIRROR, d)
            if os.path.isdir(src) and os.path.exists(os.path.join(src, "SHA256SUMS")) and not os.path.exists(dst):
                tmp = dst + ".part"
                shutil.rmtree(tmp, ignore_errors=True)
                shutil.copytree(src, tmp)
                os.rename(tmp, dst)
                n += 1
        return f"copied {n}"
    except Exception as e:
        return f"failed ({type(e).__name__})"


def run(prefix=""):
    started, t0 = utc(), time.time()
    now = datetime.now(timezone.utc)
    os.makedirs(DATA, exist_ok=True)
    lock = open(os.path.join(DATA, ".lock"), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another run is active")
    key = read_key()
    folder = os.path.join(DATA, prefix + date.today().isoformat())
    os.mkdir(folder)  # fails if the day exists: nothing is overwritten
    rows, deadline = [], t0 + MAX_RUN
    todo = jobs(now)
    done, timed_out = 0, False
    old = signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, MAX_RUN)
    try:
        for i, (stem, ext, source, base, params) in enumerate(todo):
            if i:
                time.sleep(PAUSE)
            q = {**params, "securityToken": key} if source == "entsoe" else params
            url = base + ("?" + urllib.parse.urlencode(q) if q else "")
            a = utc()
            status, body, err, tries = fetch(url, "*/*", deadline)
            b = utc()
            name = f"{stem}.{ext}.gz"
            raw = body
            if key.encode() in raw:  # never store the key
                raw, err = b"", "body held the key, dropped"
            with open(os.path.join(folder, name), "xb") as fh:
                fh.write(gzip.compress(raw, 6, mtime=0))
            rows.append([name, source, a, b, status, tries, len(raw),
                         hashlib.sha256(raw).hexdigest(), kind(source, status, raw), scrub(err, key)])
            done = i + 1
    except RunTimeout:
        timed_out = True
        rows = rows[:done]
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, old)
    for stem, ext, source, _, _ in todo[done:]:
        rows.append([f"{stem}.{ext}.gz", source, "", "", "", 0, 0, "", "timeout", "run time limit"])
    with open(os.path.join(folder, "requests.tsv"), "x", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter="\t")
        w.writerow("file source started_utc ended_utc status tries bytes sha256 kind error".split())
        w.writerows(rows)
    count = {}
    for r in rows:
        k = f"{r[4]} {r[8]}"
        count[k] = count.get(k, 0) + 1
    info = {"started_utc": started, "window_utc": [t.isoformat() for t in window(now)],
            "requests_planned": len(todo), "timeout": timed_out, "status_counts": count, "ended_requests_utc": utc(),
            "collector_sha256": sha(os.path.abspath(__file__))}
    with open(os.path.join(folder, "run.json"), "x", encoding="utf-8") as fh:
        json.dump(info, fh, indent=1)
    result = {"folder": folder, "seconds": round(time.time() - t0), "timeout": timed_out, "counts": count,
              "ots": stamp(folder), "mirror": mirror()}
    with open(os.path.join(DATA, "runs.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ended_utc": utc(), **result}) + "\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trial", action="store_true", help="store in a folder marked trial-")
    sys.exit(run("trial-" if ap.parse_args().trial else ""))
