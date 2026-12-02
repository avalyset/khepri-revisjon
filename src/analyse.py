#!/usr/bin/env python3
"""Analysis for khepri-revisjon. Method: PREREG.md. Run once, after collection has ended.

Usage: analyse.py --data DIR --khepri DIR --start YYYY-MM-DD --out DIR --collection-has-ended
Needs numpy and pandas (for Khepri).
"""
import argparse
import csv
import gzip
import hashlib
import importlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

import numpy as np

CHANGED, SENS_ABS, SENS_REL, REL_MIN = 0.001, 1.0, 0.01, 5.0
OLD = 32                      # older than 32 days: age 33 or more
H1_MAX, H2_MAX = 0.01, 0.60
VISIBLE, MATERIAL, READING_PCT = 0.05, 0.60, 15.0
DAYS, EXTRA, MIN_OK = 56, 14, 49
KHEPRI_ZONES = ["NO1", "NO2", "NO3", "NO4", "NO5", "SE1", "SE2", "SE3", "SE4"]
CI_SHA = "47c8a514af291a9eea5634e19e0444b0e5ef3272229b07472d620ee928268bd5"
FACTORS_SHA = "7894ad041d3c68c826fb07ffdc6382b46153afbf18e684ddb6ac5dfef542a5bb"
PSR = {"B01": "Biomass", "B02": "Fossil Brown coal/Lignite", "B03": "Fossil Coal-derived gas",
       "B04": "Fossil Gas", "B05": "Fossil Hard coal", "B06": "Fossil Oil", "B07": "Fossil Oil shale",
       "B08": "Fossil Peat", "B09": "Geothermal", "B10": "Hydro Pumped Storage",
       "B11": "Hydro Run-of-river and poundage", "B12": "Hydro Water Reservoir", "B13": "Marine",
       "B14": "Nuclear", "B15": "Other renewable", "B16": "Solar", "B17": "Waste",
       "B18": "Wind Offshore", "B19": "Wind Onshore", "B20": "Other", "B25": "Energy storage"}
STEP = {"PT15M": 15, "PT30M": 30, "PT60M": 60, "PT1H": 60, "PT5M": 5}
UTC = timezone.utc
EPS = 1e-9                    # decimals such as 0.002-0.001 are not exact in floating point


def above(x, limit):
    return x > limit + EPS


def at_least(x, limit):
    return x >= limit - EPS


# ---------- reading ----------
def _t(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(UTC)


def parse_entsoe(body):
    """{series: {hour: (value, step)}} from an A75, A65 or A11 document."""
    root = ET.fromstring(body)
    for e in root.iter():
        e.tag = e.tag.rsplit("}", 1)[-1]
    if root.tag == "Acknowledgement_MarketDocument":
        return {}
    doc = root.findtext("type")
    parts = defaultdict(dict)  # series -> {minute start: (value, step)}
    for ts in root.findall("TimeSeries"):
        if doc == "A75":
            psr = ts.findtext("MktPSRType/psrType")
            # inBiddingZone marks generation, outBiddingZone marks consumption (pumping)
            way = "generation" if ts.find("inBiddingZone_Domain.mRID") is not None else "consumption"
            series = f"{psr} {way}"
        else:
            series = "load" if doc == "A65" else "flow"
        curve = ts.findtext("curveType")
        for p in ts.findall("Period"):
            step = STEP.get(p.findtext("resolution"))
            if step is None:
                raise ValueError("unknown resolution")
            a, b = _t(p.findtext("timeInterval/start")), _t(p.findtext("timeInterval/end"))
            n = int((b - a).total_seconds() // 60 // step)
            got = {int(q.findtext("position")): float(q.findtext("quantity")) for q in p.findall("Point")}
            last = None
            for i in range(1, n + 1):
                last = got.get(i, last if curve == "A03" else None)
                if last is not None:
                    parts[series][a + timedelta(minutes=step * (i - 1))] = (last, step)
    return {s: to_hours(v) for s, v in parts.items()}


def to_hours(parts):
    """Hour means. An hour counts only when its parts cover 60 minutes."""
    acc = defaultdict(list)
    for t, (v, step) in parts.items():
        acc[t.replace(minute=0, second=0)].append((v, step))
    return {h: (sum(v * s for v, s in L) / 60.0, max(s for _, s in L))
            for h, L in acc.items() if sum(s for _, s in L) == 60}


def parse_elhub(body):
    """{area: {series: {hour: (MW, 60)}}} for NO1-NO5."""
    out = defaultdict(lambda: defaultdict(dict))
    for area in json.loads(body)["data"]:
        if not re.fullmatch(r"NO[1-5]", area["id"]):
            continue
        for rows in area["attributes"].values():
            if not isinstance(rows, list):
                continue
            for r in rows:
                a, b = _t(r["startTime"]), _t(r["endTime"])
                if b - a != timedelta(hours=1):
                    continue
                label = " ".join(str(r[k]) for k in ("productionGroup", "consumptionGroup", "adjacentPriceArea") if r.get(k))
                for k, v in r.items():
                    if k.lower().endswith("quantitykwh") and v is not None:
                        out[area["id"]][f"{label} {k}".strip()][a] = (float(v) / 1000.0, 60)
    return out


def parse_datacentre(body):
    """{area: {series: {day: (kWh, day)}}}. Semicolon file with decimal comma."""
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    out = defaultdict(lambda: defaultdict(dict))
    for r in csv.DictReader(body.decode("utf-8-sig").splitlines(), delimiter=";"):
        if r["VOLUM_KWH"].strip():
            d = datetime.fromisoformat(r["BRUKSDØGN"][:10]).replace(tzinfo=UTC)
            out[r["PRISOMRÅDE"]]["data centres kWh"][d] = (float(r["VOLUM_KWH"].replace(",", ".")), 1440)
    return out


# ---------- state per value ----------
class Value:
    __slots__ = "first last d0 d1 n of ol on rf rl rn step0 mixed".split()

    def __init__(self, v, d, step):
        self.first = self.last = v
        self.d0 = self.d1 = d
        self.n, self.step0, self.mixed = 1, step, False
        self.of = self.ol = self.rf = self.rl = None
        self.on = self.rn = 0

    def see(self, v, d, step):
        self.last, self.d1, self.n = v, d, self.n + 1
        self.mixed = self.mixed or step != self.step0

    def age(self, v, age):
        if age > OLD:
            self.of = v if self.on == 0 else self.of
            self.ol, self.on = v, self.on + 1
        else:
            self.rf = v if self.rn == 0 else self.rf
            self.rl, self.rn = v, self.rn + 1


class Store:
    """Folds retrievals in date order. Keeps first, last and old/recent values, not every retrieval."""

    def __init__(self):
        self.v = {}                     # (data set, zone, series, time) -> Value
        self.seen = {}                  # (data set, zone, time) -> [first date, last date, number]
        self.steps = defaultdict(Counter)  # (data set, zone) -> Counter of age in days

    def add(self, ds, zone, series, d):
        """One retrieval of one zone: series = {name: {time: (value, step)}}, d = retrieval date."""
        times = set()
        for name, hours in series.items():
            for t, (v, step) in hours.items():
                times.add(t)
                age = (d - t.date()).days
                k = (ds, zone, name, t)
                x = self.v.get(k)
                if x is None:
                    x = self.v[k] = Value(v, d, step)
                else:
                    limit = 1.0 if ds == "datacentre" else CHANGED
                    if above(abs(v - x.last), limit):
                        self.steps[(ds, zone)][age] += 1
                    x.see(v, d, step)
                x.age(v, age)
        for t in times:
            s = self.seen.setdefault((ds, zone, t), [d, d, 0])
            s[1], s[2] = d, s[2] + 1


# ---------- measures ----------
def summarise(pairs, unit=1.0):
    """M1 and M2 for a list of (first, last). unit = 1000 for kWh per day."""
    a = np.array(pairs, dtype=float).reshape(-1, 2)
    diff = a[:, 1] - a[:, 0]
    ch = np.abs(diff) > CHANGED * unit + EPS
    base = np.abs(a[:, 0]) >= REL_MIN * unit - EPS
    rel = np.full(len(a), np.nan)
    rel[base] = diff[base] / np.abs(a[base, 0])
    pct = lambda x: ([float(q) for q in np.percentile(x, [0, 5, 25, 50, 75, 95, 100])] if len(x) else [])
    n = len(a)
    return {"compared": n, "changed": int(ch.sum()), "share": float(ch.mean()) if n else None,
            "changed_abs_sensitivity": int((np.abs(diff) >= SENS_ABS * unit - EPS).sum()),
            "relative_base": int(base.sum()),
            "changed_1pct": int((ch & base & (np.abs(np.nan_to_num(rel)) >= SENS_REL - EPS)).sum()),
            "diff_percentiles": pct(diff[ch]), "abs_diff_percentiles": pct(np.abs(diff[ch])),
            "rel_diff_percentiles": pct(rel[ch & base]),
            "abs_rel_diff_percentiles": pct(np.abs(rel[ch & base]))}


def describe(store):
    """Per (data set, zone, series) and per (data set, zone), and overall per data set."""
    groups, extra = defaultdict(list), defaultdict(Counter)
    for (ds, zone, name, t), x in store.v.items():
        z = store.seen[(ds, zone, t)]
        keys = ((ds, zone, name), (ds, zone, "ALL"), (ds, "ALL", "ALL"))
        for k in keys:
            extra[k]["seen_once"] += x.n < 2
            extra[k]["appeared"] += x.d0 > z[0]
            extra[k]["disappeared"] += x.d1 < z[1]
            extra[k]["resolution_changed"] += x.mixed
            if x.n >= 2:
                groups[k].append((x.first, x.last))
    out = []
    for k in sorted(extra):
        unit = 1000.0 if k[0] == "datacentre" else 1.0
        out.append({"dataset": k[0], "zone": k[1], "series": k[2], **summarise(groups[k], unit), **extra[k]})
    return out


def delay(store):
    out = []
    tot = defaultdict(Counter)
    for (ds, zone), c in store.steps.items():
        tot[(ds, zone)] += c
        tot[(ds, "ALL")] += c
    for (ds, zone), c in sorted(tot.items()):
        n = sum(c.values())
        within = {f"within_{m}_days": sum(v for a, v in c.items() if a <= m) / n for m in (2, 7, 32)}
        out.append({"dataset": ds, "zone": zone, "steps": n, **within, "steps_by_age": dict(sorted(c.items()))})
    return out


def h1(store):
    """H1: A75, nine zones, values older than 32 days. Recent values are described."""
    old, recent = defaultdict(list), defaultdict(list)
    for (ds, zone, name, t), x in store.v.items():
        if ds != "A75" or zone not in KHEPRI_ZONES:
            continue
        if x.on >= 2:
            old[zone].append((x.of, x.ol)); old["ALL"].append((x.of, x.ol))
        if x.rn >= 2:
            recent[zone].append((x.rf, x.rl)); recent["ALL"].append((x.rf, x.rl))
    o = {z: summarise(old[z]) for z in KHEPRI_ZONES + ["ALL"]}
    share = o["ALL"]["share"]
    return {"old": o, "recent": {z: summarise(recent[z]) for z in KHEPRI_ZONES + ["ALL"]},
            "share": share, "holds": None if share is None else bool(share < H1_MAX)}


def load_khepri(path):
    for rel, want in (("ci.py", CI_SHA), ("factors.py", FACTORS_SHA)):
        with open(os.path.join(path, "src", "khepri", rel), "rb") as fh:
            if hashlib.sha256(fh.read()).hexdigest() != want:
                raise SystemExit(f"{rel} is not the pinned Khepri v1.5 file")
    sys.path.insert(0, os.path.join(path, "src"))
    return importlib.import_module("khepri.ci")


def frames(store, zone):
    """First and last A75 generation for the hours seen in two or more retrievals, on a full hourly grid."""
    import pandas as pd
    hours = sorted({t for (ds, z, t), s in store.seen.items() if ds == "A75gen" and z == zone and s[2] >= 2})
    if not hours:
        return None, None, 0
    inside = set(hours)
    cols = {"first": defaultdict(dict), "last": defaultdict(dict)}
    for (ds, z, name, t), x in store.v.items():
        if ds == "A75" and z == zone and t in inside and name.endswith(" generation"):
            psr = PSR.get(name.split()[0], name.split()[0])
            cols["first"][psr][t] = x.first
            cols["last"][psr][t] = x.last
    grid = pd.date_range(hours[0], hours[-1], freq="h")
    made = [pd.DataFrame({p: pd.Series(v, dtype=float) for p, v in cols[w].items()}).reindex(grid).sort_index(axis=1)
            for w in ("first", "last")]
    return made[0], made[1], len(hours)


def level(diff, pct):
    if above(abs(pct), READING_PCT):
        return "changes the reading"
    if at_least(abs(diff), MATERIAL):
        return "material"
    return "visible" if at_least(abs(diff), VISIBLE) else "below visible"


def h2(store, ci):
    out = {}
    for zone in KHEPRI_ZONES:
        f, l, n = frames(store, zone)
        if f is None:
            out[zone] = None
            continue
        a, b = ci.compute(f), ci.compute(l)
        d = float(b["ci"] - a["ci"])
        pct = 100.0 * d / float(a["ci"])
        out[zone] = {"hours": n, "grid_hours": len(f), "ci_first": float(a["ci"]), "ci_last": float(b["ci"]),
                     "change_g": d, "change_pct": pct, "level": level(d, pct),
                     "clean_first": a["n_clean"], "clean_last": b["n_clean"],
                     "coverage_first_pct": 100.0 * a["n_clean"] / n, "coverage_last_pct": 100.0 * b["n_clean"] / n,
                     "material_first": sorted(a["material"]), "material_last": sorted(b["material"]),
                     "changed_side": sorted(set(a["material"]) ^ set(b["material"])),
                     "missing_factor": sorted(a["missing_factor"])}
    full = all(out[z] is not None and np.isfinite(out[z]["change_g"]) for z in KHEPRI_ZONES)
    holds = (all(abs(out[z]["change_g"]) < H2_MAX for z in KHEPRI_ZONES) if full else None)
    return {"zones": out, "holds": holds}


# ---------- days ----------
def day_ok(rows):
    """A day succeeds when every A75 request for the nine zones got a data document."""
    need = [r for r in rows if r["file"].startswith("A75_") and r["file"].split("_")[1] in KHEPRI_ZONES]
    return {r["file"].split("_")[1] for r in need} == set(KHEPRI_ZONES) and all(r["kind"] == "data" for r in need)


def select_days(ok, start):
    """Study dates: 56, plus extra days until 49 succeed, at most 14. ok = {date: bool}."""
    days = [start + timedelta(days=i) for i in range(DAYS)]
    good = sum(ok.get(d, False) for d in days)
    for i in range(EXTRA):
        if good >= MIN_OK:
            break
        d = start + timedelta(days=DAYS + i)
        days.append(d)
        good += ok.get(d, False)
    return days, good


def read_rows(folder):
    with open(os.path.join(folder, "requests.tsv"), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


def feed(store, name, body, d):
    """Adds one saved response to the store."""
    stem = name.split(".")[0]
    if stem.startswith(("A75_", "A65_")):
        ds, zone, _ = stem.split("_")
        series = parse_entsoe(body)
        store.add(ds, zone, series, d)
        if ds == "A75":
            gen = {t for s, v in series.items() if s.endswith(" generation") for t in v}
            for t in gen:
                s = store.seen.setdefault(("A75gen", zone, t), [d, d, 0])
                s[1], s[2] = d, s[2] + 1
    elif stem.startswith("A11_"):
        store.add("A11", stem[4:-8], parse_entsoe(body), d)
    elif stem.startswith("elhub_consumption_datacenter"):
        for zone, series in parse_datacentre(body).items():
            store.add("datacentre", zone, series, d)
    elif stem.startswith("elhub_"):
        ds = "elhub " + re.sub(r"_\d{4}-\d\d$", "", stem[6:])
        for zone, series in parse_elhub(body).items():
            store.add(ds, zone, series, d)


def run(data, khepri, start, out):
    ci = load_khepri(khepri)
    found = {date.fromisoformat(n): os.path.join(data, n) for n in os.listdir(data) if re.fullmatch(r"\d{4}-\d\d-\d\d", n)}
    ok = {d: day_ok(read_rows(p)) for d, p in found.items() if os.path.exists(os.path.join(p, "requests.tsv"))}
    days, good = select_days(ok, start)
    store, kinds, bad = Store(), {}, []
    for d in days:
        if d not in ok:
            continue
        rows = read_rows(found[d])
        kinds[d.isoformat()] = dict(Counter(r["kind"] for r in rows))
        for r in rows:
            if r["kind"] != "data":
                continue
            with gzip.open(os.path.join(found[d], r["file"])) as fh:
                body = fh.read()
            if hashlib.sha256(body).hexdigest() != r["sha256"]:
                bad.append([d.isoformat(), r["file"], "hash differs"])
                continue
            try:
                feed(store, r["file"], body, d)
            except (ET.ParseError, ValueError, KeyError) as e:
                bad.append([d.isoformat(), r["file"], type(e).__name__])
    result = {"days": [d.isoformat() for d in days], "successful_days": good,
              "missing_days": [d.isoformat() for d in days if d not in ok],
              "unsuccessful_days": [d.isoformat() for d in days if d in ok and not ok[d]],
              "requests_by_kind": kinds, "left_out_files": bad,
              "H1": h1(store), "H2": h2(store, ci), "delay": delay(store), "describe": describe(store)}
    os.makedirs(out)
    with open(os.path.join(out, "results.json"), "x", encoding="utf-8") as fh:
        json.dump(result, fh, indent=1, ensure_ascii=False)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for a in ("--data", "--khepri", "--start", "--out"):
        ap.add_argument(a, required=True)
    ap.add_argument("--collection-has-ended", action="store_true", required=True)
    x = ap.parse_args()
    r = run(x.data, x.khepri, date.fromisoformat(x.start), x.out)
    print(json.dumps({"H1": r["H1"]["holds"], "H2": r["H2"]["holds"], "days": r["successful_days"]}))
