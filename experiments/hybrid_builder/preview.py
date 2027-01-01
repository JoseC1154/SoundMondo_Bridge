# FILE: experiments/hybrid_builder/preview.py
"""Static, self-contained reading view for a reviewed sketch."""
from html import escape


def label(value):
    return escape(value.replace("_", " "))


def card(p):
    notes, strikes = p["notes"], p["velocities"]
    if p["muted"]:
        cue = "Muted · independent · keyboard control off"
    else:
        touch = {(1, 127): "Every strike", (1, 79): "Soft strikes", (80, 127): "Firm strikes"}
        cue = (f'{touch.get(tuple(strikes), "Selected strikes")} ({strikes[0]}–{strikes[1]})'
               f' · notes {notes[0]}–{notes[1]}')
    status = "Permission pending" if not p["permission_for"] else "Permission declared only"
    intent = p["pressure"]
    gesture = "No pressure requested"
    if intent:
        expr = p["expression"]
        evidence = ("unavailable" if expr["status"] == "unavailable" else
                    f'documented only · H0 p. {expr["page"]} · routing unverified')
        gesture = f'{label(intent["source"])} → {label(intent["target"])} · {evidence}'
    return f"""<article><small>PART {p['slot']} · {escape(p['engine'])}</small>
<h3>{escape(p['name'])}</h3><strong>{cue}</strong>
<p>{label(p['source'])} · {label(p['dependency'])}<br>{status}</p>
<p>{gesture}</p></article>"""


def render(report):
    cards = "".join(map(card, report["parts"]))
    risks = "".join(f"<li>{escape(w)}</li>" for w in report["warnings"])
    pools = ""
    for model, title in (("montage_m_3_00", "MONTAGE M 3.00"), ("esp_3_0_1", "ESP 3.0.1")):
        pools += f"<article><h3>{title}</h3>"
        for key, info in report["voices"][model].items():
            flag = " · over estimate" if info["exceeded"] else ""
            pools += f'<p>{label(key).upper()} · {info["demand"]} / {info["ceiling"]}{flag}</p>'
        pools += "</article>"
    pairs = ", ".join(f"{a} + {b}" for a, b in report["overlapping_slots"]) or "none"
    count = sum(report["sounding"].values())
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Hybrid sketch · SynthKitchen Studio</title>
<style>
body{{font:1rem/1.5 system-ui;background:#121117;color:#faf6fc;max-width:65rem;margin:auto;padding:4vw}}
small,h2,strong{{color:#ff9fc2}} article{{background:#24212d;padding:1rem;border-radius:1rem}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,19rem),1fr));gap:1rem}}
h3{{margin:.4rem 0}} li{{margin:.5rem 0}} summary{{cursor:pointer}}
</style><main><small>SynthKitchen Studio · MONTAGE Edition</small>
<h1>Hybrid sketch</h1><strong>Plan only · No playable sound, routing or export</strong>
<h2>1 · Shape the touch</h2><p>Compare soft and firm strikes. Which layers should stay under both?</p>
<section>{cards}</section><p>Parts sharing keys and velocities · {pairs}</p>
<h2>2 · Check a sustained chord</h2>
<p>Estimated peak per pool for {count} sounding notes including pedal and release tails.
Separate peaks can occur on different strikes.</p><section>{pools}</section>
<p>Original PCM scenario for “my sample” layers · {report['original_pcm_bytes_scenario']:,} bytes.
Device memory unknown.</p>
<h2>3 · Resolve before building</h2><ul>{risks}</ul>
<details><summary>Review fingerprint</summary><code style="overflow-wrap:anywhere">{report['plan_sha256']}</code>
<p>Identifies this plan only. No source audio or Performance was checked.</p></details></main></html>"""
