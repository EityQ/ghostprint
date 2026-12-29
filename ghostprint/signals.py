"""Fingerprint signal definitions, entropy heuristics, and analysis.

Entropy model (read this before quoting any number)
---------------------------------------------------
Each signal carries a heuristic estimate, in bits, of its
self-identifying information: roughly, how much it narrows down the
set of browsers that could have produced the observed value. The
starting points are the published measurements from Eckersley (2010),
"How Unique Is Your Web Browser?" (the EFF Panopticlick study), which
measured e.g. ~10.0 bits for the user-agent string, ~4.8 bits for
screen resolution/colour depth, ~3.0 bits for timezone, and very high
values for plugin and font lists on the browsers of that era.

Those 2010 plugin/font figures no longer hold: modern browsers expose
a near-constant plugin list (typically the built-in PDF viewer
entries) and several engines now standardise or randomise canvas,
audio, and font enumeration. The table below therefore discounts
plugin/mime counts heavily and treats canvas/WebGL/audio/font signals
conservatively. Every value is an order-of-magnitude heuristic for a
typical desktop browser population, not a measurement of any real
population, and not a property of the specific value observed (a rare
value carries more information than a common one; this model only
adjusts for that in a few documented cases).

Combined estimate: summing per-signal bits assumes statistical
independence, which is false - platform, user agent, WebGL renderer,
and hardware signals are strongly correlated. ghostprint therefore
reports both the naive sum and a correlation-discounted figure
(naive x CORRELATION_DISCOUNT). The discount factor is itself a crude
heuristic: joint entropy is substantially below the sum because the
signals describe one machine, and 0.55 calibrates a full-signal
desktop payload to the low-20s of bits - consistent with modern
studies finding most desktop fingerprints unique within datasets of
hundreds of thousands to millions of browsers, and well above the
~18-bit mean combined entropy Eckersley reported in 2010 for a
smaller signal set. It is a calibration choice, not a measurement. Treat "1 in N" as an
illustrative magnitude, never as a precise anonymity-set size.
"""


# Crude correction for inter-signal correlation; see module docstring.
CORRELATION_DISCOUNT = 0.55

CAVEATS = [
    "Per-signal bits are heuristics for a typical desktop population, "
    "not measurements; a rare value identifies more than a common one.",
    "Signals correlate (user agent, platform, WebGL renderer and "
    "hardware describe the same machine), so the naive sum overstates "
    "uniqueness; the discounted figure is a crude correction, not a "
    "statistical model.",
    "Uniqueness is relative to a reference population ghostprint does "
    "not have. '1 in N' illustrates magnitude only - it is not your "
    "anonymity set on any real site.",
    "A fingerprint need not be unique to be useful for tracking: "
    "stability over time and combination with IP address, cookies, or "
    "account logins matter as much as raw entropy.",
]


class Signal(object):
    """One fingerprint signal: identity, heuristic entropy, advice."""

    def __init__(self, key, label, category, base_bits, rationale,
                 advice):
        self.key = key
        self.label = label
        self.category = category
        self.base_bits = base_bits
        self.rationale = rationale
        self.advice = advice


SIGNALS = [
    Signal(
        "user_agent", "User agent", "browser", 8.0,
        "Eckersley (2010) measured ~10.0 bits; UA reduction and "
        "frozen UA strings in Chromium/Firefox have since lowered "
        "this, so 8 bits is used for a detailed UA string.",
        "Use a browser that reduces/freezes the UA string (or sends "
        "reduced Client Hints); avoid UA-spoofing extensions, which "
        "usually create rarer, more identifying combinations."),
    Signal(
        "platform", "Platform", "browser", 1.0,
        "Few common values (Win32, MacIntel, Linux x86_64) and strongly "
        "correlated with the user agent.",
        "Little to do directly; it is mostly redundant with the user "
        "agent. Browsers that standardise it help at the margins."),
    Signal(
        "screen", "Screen resolution / colour depth", "display", 4.0,
        "Eckersley (2010) measured ~4.8 bits for resolution plus "
        "colour depth; common laptop resolutions carry less, unusual "
        "multi-monitor or scaled setups carry more.",
        "Use a common window size (some browsers letterbox the "
        "viewport to rounded sizes); avoid maximising on unusual "
        "resolutions when privacy matters."),
    Signal(
        "timezone", "Timezone", "locale", 2.5,
        "Eckersley (2010) measured ~3.0 bits; the value is also a "
        "coarse location signal.",
        "A VPN does not change the timezone your browser reports. "
        "Privacy browsers can report UTC; otherwise keep OS timezone "
        "consistent with where your traffic appears to come from."),
    Signal(
        "languages", "Languages", "locale", 2.0,
        "Primary language is common; each additional accepted language "
        "and their ordering narrow the set further.",
        "Trim the accepted-languages list to what you actually read; "
        "a long, unusual list is a strong locale fingerprint."),
    Signal(
        "canvas_hash", "Canvas rendering hash", "rendering", 6.5,
        "Canvas output varies with GPU, driver, OS font rasterisation "
        "and antialiasing; studies consistently rank it among the "
        "highest-entropy single signals. Discounted here because some "
        "browsers now randomise or block readback.",
        "Use a browser that randomises canvas readback per site or "
        "prompts before allowing it; blocking it outright can itself "
        "be a distinguishing trait."),
    Signal(
        "webgl", "WebGL vendor / renderer", "rendering", 5.0,
        "The unmasked renderer string names the GPU model family, "
        "which correlates with platform and hardware but still splits "
        "the population into many hardware classes.",
        "Privacy browsers can mask the renderer string or disable "
        "WebGL; expect breakage on 3D/maps content if disabled."),
    Signal(
        "hardware_concurrency", "Hardware concurrency (CPU cores)",
        "hardware", 1.5,
        "Core counts cluster on a few values (4/8/12/16); unusual "
        "counts identify more.",
        "Some privacy browsers cap or standardise the reported core "
        "count; there is no user-facing setting in mainstream ones."),
    Signal(
        "device_memory", "Device memory", "hardware", 1.0,
        "Only exposed by Chromium-family browsers, in coarse buckets; "
        "absence of the value is itself a browser-family signal.",
        "No direct control in mainstream browsers; a non-Chromium "
        "browser does not expose it at all."),
    Signal(
        "touch_support", "Touch support", "hardware", 0.7,
        "Mostly a device-class signal (desktop vs convertible vs "
        "phone/tablet).",
        "Little to change; it mainly confirms device class already "
        "implied by other signals."),
    Signal(
        "plugins", "Plugin / MIME type counts", "browser", 0.5,
        "Eckersley (2010) measured ~15 bits, but modern browsers "
        "expose a near-constant built-in list, so this is now close "
        "to noise unless the counts are unusual.",
        "Nothing to do on a modern browser; unusual counts usually "
        "come from legacy plugins - remove those."),
    Signal(
        "fonts", "Detected fonts (estimate)", "rendering", 4.5,
        "Eckersley (2010) measured ~13.9 bits for full font "
        "enumeration. ghostprint only probes a small font list by "
        "canvas text measurement, so it estimates a lower figure; a "
        "real tracker probing hundreds of fonts learns more.",
        "Avoid installing large font collections on your main "
        "profile; privacy browsers restrict font enumeration to a "
        "standard set."),
    Signal(
        "audio_hash", "Audio context hash", "rendering", 4.0,
        "OfflineAudioContext rendering varies with audio stack and "
        "hardware; published studies find it moderately identifying "
        "and fairly stable.",
        "Browsers that randomise audio output per site reduce this; "
        "there is no mainstream user setting for it."),
]

SIGNALS_BY_KEY = dict((s.key, s) for s in SIGNALS)


def _is_present(value):
    return value is not None and value != "" and value != [] \
        and value != {}


def _fmt(value, limit=90):
    text = str(value)
    if len(text) > limit:
        text = text[:limit - 3] + "..."
    return text


def _extract(payload):
    """Map a raw payload dict to {signal_key: (display, bits)}.

    Only signals actually present in the payload are returned.
    Unknown keys are ignored; malformed values are skipped rather
    than raising, so a partial payload still analyses cleanly.
    """
    found = {}

    def put(key, display, bits=None):
        signal = SIGNALS_BY_KEY[key]
        found[key] = (display, signal.base_bits if bits is None
                      else bits)

    if _is_present(payload.get("user_agent")):
        ua = str(payload["user_agent"])
        # A short/reduced UA carries less than the 2010-era string.
        bits = 8.0 if len(ua) >= 80 else 5.0
        put("user_agent", _fmt(ua), bits)
    if _is_present(payload.get("platform")):
        put("platform", _fmt(payload["platform"]))

    width = payload.get("screen_width")
    height = payload.get("screen_height")
    if isinstance(width, (int, float)) and isinstance(height,
                                                      (int, float)):
        display = "%dx%d" % (width, height)
        if _is_present(payload.get("color_depth")):
            display += ", %s-bit colour" % payload["color_depth"]
        if _is_present(payload.get("pixel_ratio")):
            display += ", pixel ratio %s" % payload["pixel_ratio"]
        if _is_present(payload.get("avail_width")) and \
                _is_present(payload.get("avail_height")):
            display += " (available %sx%s)" % (
                payload["avail_width"], payload["avail_height"])
        put("screen", display)

    if _is_present(payload.get("timezone")):
        display = str(payload["timezone"])
        if _is_present(payload.get("timezone_offset_minutes")):
            display += " (UTC offset %s min)" % \
                payload["timezone_offset_minutes"]
        put("timezone", _fmt(display))

    languages = payload.get("languages")
    if isinstance(languages, list) and languages:
        # Each extra language adds a little; capped to stay honest.
        bits = min(2.0 + 0.5 * (len(languages) - 1), 4.0)
        put("languages", _fmt(", ".join(str(x) for x in languages)),
            bits)
    elif _is_present(payload.get("language")):
        put("languages", _fmt(payload["language"]), 1.5)

    if _is_present(payload.get("canvas_hash")):
        put("canvas_hash", _fmt(payload["canvas_hash"]))

    vendor = payload.get("webgl_vendor")
    renderer = payload.get("webgl_renderer")
    if _is_present(vendor) or _is_present(renderer):
        parts = [str(x) for x in (vendor, renderer) if _is_present(x)]
        put("webgl", _fmt(" / ".join(parts)))

    cores = payload.get("hardware_concurrency")
    if isinstance(cores, (int, float)) and cores > 0:
        bits = 1.5 if cores in (2, 4, 6, 8, 12, 16) else 2.5
        put("hardware_concurrency", "%s logical cores" % cores, bits)

    memory = payload.get("device_memory")
    if isinstance(memory, (int, float)) and memory > 0:
        put("device_memory", "%s GB (browser-reported bucket)" % memory)

    touch = payload.get("touch_support")
    points = payload.get("max_touch_points")
    if isinstance(touch, bool) or isinstance(points, (int, float)):
        if _is_present(points):
            display = "%s (max touch points: %s)" % (
                "yes" if touch else "no", points)
        else:
            display = "yes" if touch else "no"
        put("touch_support", display)

    plugins = payload.get("plugin_count")
    mimes = payload.get("mime_type_count")
    if isinstance(plugins, (int, float)) or \
            isinstance(mimes, (int, float)):
        display = "%s plugins, %s MIME types" % (
            plugins if _is_present(plugins) else "?",
            mimes if _is_present(mimes) else "?")
        # The near-constant modern list is ~0.2 bits; unusual counts
        # (legacy plugins) identify more.
        standard = plugins in (0, 5) and mimes in (0, 2, None)
        put("plugins", display, 0.2 if standard else 1.5)

    fonts = payload.get("fonts_detected")
    font_count = payload.get("font_count")
    if isinstance(fonts, list):
        count = len(fonts)
        display = "%d of probed fonts detected" % count
        if fonts:
            display += ": " + _fmt(", ".join(str(x) for x in fonts),
                                    70)
        bits = min(1.5 + 0.25 * count, 4.5) if count else 0.8
        put("fonts", display, bits)
    elif isinstance(font_count, (int, float)):
        bits = min(1.5 + 0.25 * font_count, 4.5) if font_count else 0.8
        put("fonts", "%s fonts detected" % font_count, bits)

    if _is_present(payload.get("audio_hash")):
        put("audio_hash", _fmt(payload["audio_hash"]))

    return found


def analyze(payload):
    """Analyse a fingerprint payload dict. Returns a report dict.

    Raises ValueError if payload is not a dict or contains no
    recognisable signals.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload must be a JSON object")
    found = _extract(payload)
    if not found:
        raise ValueError("no recognisable fingerprint signals in "
                         "payload")

    entries = []
    for signal in SIGNALS:
        if signal.key not in found:
            continue
        display, bits = found[signal.key]
        entries.append({
            "key": signal.key,
            "label": signal.label,
            "category": signal.category,
            "value": display,
            "entropy_bits": round(bits, 2),
            "rationale": signal.rationale,
            "advice": signal.advice,
        })
    entries.sort(key=lambda e: -e["entropy_bits"])

    naive = sum(e["entropy_bits"] for e in entries)
    adjusted = naive * CORRELATION_DISCOUNT
    one_in = int(round(2 ** adjusted))
    missing = [s.key for s in SIGNALS if s.key not in found]

    return {
        "signals": entries,
        "signal_count": len(entries),
        "missing_signals": missing,
        "naive_entropy_bits": round(naive, 2),
        "adjusted_entropy_bits": round(adjusted, 2),
        "correlation_discount": CORRELATION_DISCOUNT,
        "one_in_n_estimate": one_in,
        "caveats": list(CAVEATS),
    }


def format_one_in_n(n):
    """Format 1-in-N without false precision (2 significant figures)."""
    if n < 1000:
        return "1 in %d" % n
    magnitude = 10 ** (len(str(n)) - 2)
    rounded = int(round(n / float(magnitude))) * magnitude
    return "roughly 1 in {:,}".format(rounded)


def render_text(report):
    lines = []
    lines.append("fingerprint exposure report")
    lines.append("===========================")
    lines.append("")
    lines.append("%-38s %8s  %s" % ("signal", "bits", "value"))
    lines.append("%-38s %8s  %s" % ("-" * 38, "-" * 8, "-" * 30))
    for entry in report["signals"]:
        lines.append("%-38s %8.2f  %s" % (
            entry["label"][:38], entry["entropy_bits"],
            entry["value"]))
    lines.append("")
    lines.append("signals observed       : %d of %d" % (
        report["signal_count"], len(SIGNALS)))
    if report["missing_signals"]:
        lines.append("not observed           : %s" % (
            ", ".join(report["missing_signals"])))
    lines.append("naive entropy sum      : %.2f bits (assumes "
                 "independence - overstates)" %
                 report["naive_entropy_bits"])
    lines.append("adjusted estimate      : %.2f bits (x%.2f "
                 "correlation discount)" % (
                     report["adjusted_entropy_bits"],
                     report["correlation_discount"]))
    lines.append("combined uniqueness    : %s browsers" %
                 format_one_in_n(report["one_in_n_estimate"]))
    lines.append("")
    lines.append("how to read this:")
    for caveat in report["caveats"]:
        lines.append("  - " + caveat)
    lines.append("")
    lines.append("reduction advice (highest-entropy signals first):")
    seen_categories = set()
    for entry in report["signals"]:
        if entry["entropy_bits"] < 2.0:
            continue
        lines.append("  [%s] %s" % (entry["category"],
                                     entry["label"]))
        lines.append("    " + entry["advice"])
        seen_categories.add(entry["category"])
    if not seen_categories:
        lines.append("  No high-entropy signals observed; exposure "
                     "from this payload is low.")
    return "\n".join(lines) + "\n"
