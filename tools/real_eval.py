#!/usr/bin/env python3
"""Gus over real recordings on the pretend WING: how often he lands within 3 dB of the right gain.

Read only on the audio. Nothing is played and no console is contacted.

    python3 tools/real_eval.py cases.json [--out runs.jsonl] [--starts low,right,clip] [--seeds 12] [--no-dry]
    python3 tools/real_eval.py --summary runs.jsonl

cases.json is a list of recordings, one per source:
    [{"family": "lead vocal", "show": "full rig", "channel": "Vocal Mic", "file": "/path/vocal.wav", "gain": 34},
     {"family": "overheads", "show": "full rig", "channel": "Overheads", "file": ["/path/OH L.wav", "/path/OH R.wav"],
      "gain": 26},
     {"family": "noisy vocal", "show": "full rig", "channel": "Vocal Mic", "file": "/path/vocal+hiss.wav",
      "gain": 34, "ref": "/path/vocal.wav"}]
"gain" is a realistic preamp gain for that source. The recording is shifted so that, at that gain, its typical
loud 8 seconds (the median of the loudest 8-second windows) peaks right at Gus's own target for the channel: that
gain is "right". "ref" measures the level on a clean copy while Gus hears the other file (noise, bleed).

Each recording is started too low (20 dB under), right, and clipping (16 dB over), at --seeds places in the
song where it is playing, with Gus's normal settings (8 s listen, 12 dB step, 3 passes). A run is a hit when
the final gain is within 3 dB of right and Gus didn't call it silent or weak. Every run is also checked for
whether the song's loudest moment anywhere would clip at the gain Gus chose.
"""
import argparse
import collections
import json
import os
import random
import statistics
import sys

sys.path.insert(0, os.environ.get("GUS", os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import wing_autogain as G  # noqa: E402

STARTS = {"low": -20, "right": 0, "clip": 16, "hot": 26, "lowest": -30}


def pick_channel(show, want):
    src, chans, dcas = G.load_show(G.find_show(show))
    for c in chans:
        if c["grp"] in G.GAIN_GROUPS and c["n"] and c["name"] == want:
            return c, src, chans, dcas
    raise SystemExit("no channel %r in %s" % (want, show))


def run_one(case, start, seed, listen=8.0, dry=False):
    c, src, chans, dcas = pick_channel(case["show"], case["channel"])
    key = (c["grp"], c["n"])
    console, _ = G.build_sim(G.find_show(case["show"]), persist=False)
    m = console.model
    files = case["file"] if isinstance(case["file"], list) else [case["file"]]
    feed = G.AudioFeed(case.get("ref") or files[0])
    win = int(listen / G.METER_FRAME_S)
    wins = [(i, max(feed.blocks[i:i + win])) for i in range(0, max(1, len(feed.blocks) - win), win // 4)]
    act = sorted(v for _, v in wins if v > G.SILENCE_DB)
    p90 = act[int(len(act) * 0.9)] if act else -128
    playing = [i for i, v in wins if v >= p90 - 10]
    typical = statistics.median([v for _, v in wins if v >= p90 - 10]) if playing else -128
    t = G.Resolver(console, (src, chans, dcas)).resolve(channels=[c["name"]])[0][0]
    target = G.target_peak_for(t, None)
    ideal = case["gain"]
    offset = (target - typical) - ideal
    if case.get("ref"):
        feed = G.AudioFeed(files[0])
    feed.offset = offset
    m.levels[key] = feed
    if t.stereo:
        m.levels[(key[0], key[1] + 1)] = G.AudioFeed(files[1], offset) if len(files) > 1 else \
            G.AudioFeed(files[0], offset, 1 if len(G.load_audio(files[0])) > 1 else 0)
    lo, hi, _ = G.DOC_GAIN_RANGE
    g0 = max(lo, min(hi, ideal + STARTS[start]))
    for k in t.keys():
        m.sources[k]["g"] = g0
        m.audible_gain[k] = g0
    st = random.Random(seed).choice(playing) if playing else 0
    for k in t.keys():
        m.frame_no[k] = st
    opts = {"listen": listen, "target": None, "max_step": 12.0, "tolerance": G.TOLERANCE_DB,
            "dry_run": dry, "confirm": True, "max_passes": 3, "plain": True}
    lines = []
    _, results = G.run_autogain(console, [t], opts, G.Log(os.devnull), lines.append)
    r = results[0]
    final = (getattr(r, "gain_would", None) if dry else r.gain)
    final = r.gain if final is None else final
    return {"fam": case["family"], "ch": c["name"], "preset": t.preset, "target": target, "start": start,
            "seed": seed, "g0": g0, "ideal": ideal, "final": final, "err": round(final - ideal, 1),
            "outcome": r.outcome, "passes": len(r.decisions), "nf": bool(r.not_following),
            "warn": list(r.warnings), "clip_in_song": max(feed.blocks) + offset + final >= G.CLIP_DB,
            "dry": dry, "say": lines[-1] if lines else ""}


def hit(r):
    return abs(r["err"]) <= 3 and r["outcome"] not in ("weak", "silent")


def summary(rows, out=print):
    real = [r for r in rows if "err" in r and not r["dry"]]
    errs = [r for r in rows if r.get("error")]
    if errs:
        out("ERRORS %d, first: %s" % (len(errs), errs[0]))

    def line(label, xs):
        h = sum(map(hit, xs))
        hot = sum(1 for r in xs if r["err"] > 3)
        low = sum(1 for r in xs if r["err"] < -3 and r["outcome"] not in ("weak", "silent"))
        weak = sum(1 for r in xs if r["outcome"] in ("weak", "silent"))
        clip = sum(1 for r in xs if r["clip_in_song"])
        out("%-16s %4d/%-4d %4.0f%%   too hot %3d  too low %3d  silent/weak %3d  song clips %3d"
            % (label, h, len(xs), 100.0 * h / max(1, len(xs)), hot, low, weak, clip))
    by = collections.OrderedDict()
    for r in real:
        by.setdefault(r["preset"], []).append(r)
    out("By source family (Gus's preset):")
    for k, xs in by.items():
        line(k, xs)
    out("By starting gain:")
    for s in STARTS:
        xs = [r for r in real if r["start"] == s]
        if xs:
            line(s, xs)
    line("ALL", real)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cases", nargs="?")
    ap.add_argument("--out", default="real_eval.jsonl")
    ap.add_argument("--starts", default="low,right,clip")
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--no-dry", action="store_true", help="skip the dry-run copy of every run")
    ap.add_argument("--only", help="one family")
    ap.add_argument("--summary", metavar="JSONL", help="summarise an earlier run and stop")
    a = ap.parse_args(argv)
    if a.summary:
        summary([json.loads(x) for x in open(a.summary)])
        return 0
    if not a.cases:
        ap.error("give a cases.json")
    rows = []
    for case in json.load(open(a.cases)):
        if a.only and a.only != case["family"]:
            continue
        for start in a.starts.split(","):
            for seed in range(a.seeds):
                for dry in ((False,) if a.no_dry else (False, True)):
                    try:
                        rows.append(run_one(case, start, seed, dry=dry))
                    except Exception as e:      # noqa: BLE001  keep going, report at the end
                        rows.append({"fam": case["family"], "start": start, "error": repr(e)})
    with open(a.out, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    summary(rows)
    print("runs in", a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
