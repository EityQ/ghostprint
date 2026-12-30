<div align="center">

# ghostprint

**Audit your own browser fingerprint exposure — locally. Nothing leaves your machine.**

![Python](https://img.shields.io/badge/Python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Dependencies](https://img.shields.io/badge/Dependencies-none-2EA44F?style=flat-square)
![Tests](https://img.shields.io/badge/Tests-56%2F56%20passing-2EA44F?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-58A6FF?style=flat-square)

</div>

Every website you visit can read a set of browser and device
attributes — user agent, screen geometry, timezone, canvas and WebGL
rendering behaviour, installed fonts, hardware hints — without asking
permission and without storing anything on your device. Combined,
these attributes form a **browser fingerprint**: a quasi-identifier
that can recognise your browser across sites and sessions even with
cookies blocked and a VPN changing your IP address.

ghostprint measures that exposure on your own machine. It serves a
single self-contained probe page on `127.0.0.1`, your browser posts
the signals back to the local process, and the terminal prints a
per-signal report: the observed value, an estimated entropy
contribution in bits, a combined uniqueness estimate with its caveats
stated plainly, and concrete reduction advice. Pure Python standard
library, no external requests, ever. The payload is kept in memory
only unless you explicitly pass `--save`.

## Overview

- `ghostprint serve` — bind `127.0.0.1` (configurable port), serve
  the probe page, wait for your browser, print the report.
- `ghostprint analyze payload.json` — re-analyse a saved payload, or
  a synthetic one, fully offline with no server or browser involved.
- 13 signals across five categories: browser (user agent, platform,
  plugin/MIME counts), display (resolution, colour depth, pixel
  ratio, available area), locale (timezone, languages), rendering
  (canvas hash, WebGL vendor/renderer, font estimate, audio hash),
  and hardware (logical cores, device memory, touch support).

This is a self-audit tool. It fingerprints only the browser you point
at your own loopback server; it has no mode for collecting anyone
else's fingerprint, and the server cannot be reached from the
network — it binds the loopback interface only.

## Methodology

### Fingerprinting surface

The probe page enumerates attributes through standard web platform
APIs that any origin can call without permission prompts:
`navigator` properties (user agent, platform, languages, hardware
concurrency, device memory, touch points, plugin/MIME lists),
`screen` geometry, the IANA timezone from `Intl.DateTimeFormat`,
and three rendering side channels — canvas 2D rasterisation,
WebGL's unmasked vendor/renderer strings
(`WEBGL_debug_renderer_info`), and `OfflineAudioContext` output.
Fonts are estimated by canvas text measurement: if a string rendered
in `Candidate, monospace` differs in width from plain monospace, the
candidate font is very likely installed. Canvas and audio outputs
are reduced to short FNV-1a hashes for comparison; the hash is a
stable label for the rendering result, not a cryptographic digest.

The page is one inline HTML document with zero external resources —
no scripts, styles, fonts, or images from anywhere — and its only
network call is a `POST` back to the same local origin. The server
sends a restrictive Content-Security-Policy, `no-store`, and framing
protections, caps the payload at 256 KB, and validates that the body
is a JSON object containing recognisable signals before accepting it.

### Entropy estimation per signal

Each signal is assigned a heuristic estimate of its self-identifying
information, in bits: roughly, how much observing that value narrows
the set of browsers that could have produced it. The starting points
are the published measurements from Eckersley (2010), *How Unique Is
Your Web Browser?* (the EFF Panopticlick study) — about 10.0 bits for
the user-agent string, 4.8 bits for screen resolution and colour
depth, 3.0 bits for timezone, and very high values for plugin and
font enumeration on the browsers of that era — adjusted downward
where the platform has since changed:

| Signal | Bits | Basis |
| --- | ---: | --- |
| User agent | 8.0 (5.0 if short/reduced) | 10.0 measured in 2010; UA reduction/freezing has lowered it |
| Canvas hash | 6.5 | Consistently high-entropy; discounted for per-site randomisation in some browsers |
| WebGL vendor/renderer | 5.0 | GPU model family; splits the population into hardware classes |
| Screen / colour depth | 4.0 | 4.8 measured in 2010; common laptop resolutions carry less |
| Fonts (estimate) | 1.5 + 0.25/font, cap 4.5 | 13.9 measured for full enumeration in 2010; ghostprint probes only 26 fonts |
| Audio hash | 4.0 | Moderately identifying and fairly stable in published studies |
| Languages | 2.0 + 0.5/extra, cap 4.0 | Ordering and length narrow the locale set |
| Timezone | 2.5 | 3.0 measured in 2010; also a coarse location signal |
| Hardware concurrency | 1.5 (2.5 if unusual) | Core counts cluster on a few values |
| Platform | 1.0 | Few common values; correlated with the user agent |
| Device memory | 1.0 | Chromium-only, coarse buckets; absence is itself a signal |
| Touch support | 0.7 | Mostly a device-class signal |
| Plugin/MIME counts | 0.2 standard, 1.5 unusual | ~15 bits in 2010; modern lists are near-constant |

These are order-of-magnitude heuristics for a typical desktop
population, **not measurements**, and mostly not value-sensitive: a
rare value (an unusual resolution, an exotic language list) carries
more information than a common one, which the model only adjusts for
in the documented cases above (language count, font count, unusual
core/plugin counts, UA length). A real tracker probing hundreds of
fonts and additional surfaces (Client Hints, media devices, speech
voices, battery, sensors) learns more than ghostprint reports.

### Uniqueness model and its caveats

Summing per-signal bits assumes statistical independence, which is
false: user agent, platform, WebGL renderer, and hardware signals
describe the same machine and are strongly correlated, so the naive
sum overstates uniqueness. ghostprint reports both figures — the
naive sum, and an adjusted estimate applying a ×0.55 correlation
discount — and derives "roughly 1 in N" from the adjusted figure,
rounded to two significant figures to avoid false precision. The
discount is a calibration choice, not a statistical model: it puts a
full-signal desktop payload in the low-20s of bits, consistent with
modern studies finding most desktop fingerprints unique within
datasets of hundreds of thousands to millions of browsers, and above
the ~18-bit mean combined entropy reported in 2010 for a smaller
signal set.

Read the result with these limits in mind:

- Uniqueness is relative to a reference population ghostprint does
  not have. "1 in N" illustrates magnitude; it is not your anonymity
  set on any real site.
- A fingerprint need not be unique to be useful for tracking.
  Stability over time, and combination with IP address, cookies, or
  account logins, matter as much as raw entropy.
- Reducing one signal in isolation can backfire: a spoofed or
  blocked value that few real browsers produce is itself
  distinguishing. The advice favours standardisation (looking like
  many other browsers) over randomisation or spoofing, except where
  the browser randomises per site by design.

## Case study: Umber Finch (December 2026)

In December 2026, Anthropic was found to have run an undisclosed
device-fingerprinting test, codenamed **Umber Finch**, inside its
Claude desktop app. According to Anthropic's own disclosure, the
test ran from 15 to 27 December 2026 on fewer than 10% of Free,
Pro, Max and Ultra accounts (not Team or Enterprise), as a fraud
prevention measure against account farming and access reselling.
It was disabled after a researcher reverse-engineered the module,
and Anthropic said it is deleting the collected data. Anthropic
also acknowledged the inspection code was broader than the test
required and could have accessed more than it says was collected;
it states the test did not read chats, documents, or typed content.

Umber Finch is a useful reference point because it shows what
fingerprinting looks like when the collector is a native desktop
application rather than a web page. A native app runs outside the
browser sandbox and can query the operating system directly, so
its surface is far deeper than anything a website — or ghostprint
— can observe:

| Signal class | Umber Finch (native app) | ghostprint (browser) |
| --- | --- | --- |
| Machine identity | Machine IDs, hardware serial numbers, TPM public keys | Not accessible from a web page |
| Hardware | CPU, RAM, GPU, disk model | Indirect hints only: core count, device memory bucket, WebGL renderer |
| OS and security posture | OS version, disk encryption, antivirus status, licence state | Platform string in the user agent; nothing about encryption or antivirus |
| Network | Network settings, VPN/proxy use | Not visible to page JavaScript (a server sees your IP, the page does not) |
| Locale | Timezone, language, country | Timezone and language list — the one class where browser and native visibility overlap |
| Behavioural | Keyboard/mouse activity counts inside the app (per the researcher's analysis; not keystroke content) | Not measured; ghostprint collects no interaction data |
| Rendering | Not applicable | Canvas hash, WebGL strings, font estimate, audio hash — browser-specific side channels a native app does not need |

Two conclusions follow. First, the overlap is real but narrow:
timezone, language, and coarse hardware classes are visible from
both surfaces, which is why locale and rendering signals carry
meaningful entropy in the model above. Second, the scope
difference is the point: a web page cannot read your serial
numbers, TPM keys, or disk encryption status, and no browser
setting changes what an installed native application can query.
ghostprint measures the browser surface only; it says nothing
about what desktop or mobile apps on the same machine collect.
Treating "my browser fingerprint is reduced" as "my device is not
fingerprinted" is exactly the category error this case exposes.

Sources: Anthropic's disclosure as reported by
[Engadget](https://www.engadget.com/2358950/anthropic-removes-device-fingerprinting-code-from-claude-apps/)
and [MacRumors](https://www.macrumors.com/2026/12/29/anthropic-removes-claude-spyware/),
29 December 2026.

## Quick start

```bash
git clone https://github.com/EityQ/ghostprint
cd ghostprint

# Probe your browser: open the printed http://127.0.0.1:8765/ URL
python3 -m ghostprint serve

# Custom port, and keep the raw payload for later comparison
python3 -m ghostprint serve --port 9000 --save payload.json

# Re-analyse a saved (or synthetic) payload, no browser involved
python3 -m ghostprint analyze payload.json
python3 -m ghostprint analyze examples/synthetic-payload.json --json
```

## Example output

Real captured run against the synthetic payload in
`examples/synthetic-payload.json` (invented values, not a real
browser; the advice section at the end is trimmed here):

```text
$ python3 -m ghostprint analyze examples/synthetic-payload.json
fingerprint exposure report
===========================

signal                                     bits  value
-------------------------------------- --------  ------------------------------
User agent                                 8.00  Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome...
Canvas rendering hash                      6.50  a3f9c21e
WebGL vendor / renderer                    5.00  Google Inc. (NVIDIA) / ANGLE (NVIDIA, NVIDIA GeForce RTX 4060 Direct3D11 vs_5_0 ps_5_0,...
Screen resolution / colour depth           4.00  1920x1080, 24-bit colour, pixel ratio 1 (available 1920x1040)
Detected fonts (estimate)                  4.00  10 of probed fonts detected: Arial, Calibri, Cambria, Consolas, Courier New, Georgia, Segoe UI, ...
Audio context hash                         4.00  7b1d04aa
Languages                                  3.50  ro-RO, ro, en-US, en
Timezone                                   2.50  Europe/Bucharest (UTC offset -120 min)
Hardware concurrency (CPU cores)           1.50  16 logical cores
Platform                                   1.00  Win32
Device memory                              1.00  8 GB (browser-reported bucket)
Touch support                              0.70  no (max touch points: 0)
Plugin / MIME type counts                  0.20  5 plugins, 2 MIME types

signals observed       : 13 of 13
naive entropy sum      : 41.90 bits (assumes independence - overstates)
adjusted estimate      : 23.05 bits (x0.55 correlation discount)
combined uniqueness    : roughly 1 in 8,700,000 browsers
```

The full report continues with the caveats from the Methodology
section and per-signal reduction advice, highest-entropy first.

## Commands and flags

| Command / flag | What it does |
| --- | --- |
| `ghostprint serve` | Run the loopback probe server, report on your browser |
| `ghostprint analyze FILE` | Analyse a saved/synthetic payload JSON offline |
| `--port N` | Port to bind on 127.0.0.1, 0–65535 (default 8765; 0 = free port) |
| `--timeout S` | Seconds to wait for the browser, 5–3600 (default 300) |
| `--save FILE` | Also write the raw payload JSON to FILE (default: memory only) |
| `--json` | Print the report as JSON (both commands) |
| `--version` | Print version |

Exit codes: `0` success, `1` runtime error (bind failure, timeout,
unreadable/invalid payload), `2` usage error.

## Privacy properties

- Binds `127.0.0.1` only — unreachable from your LAN or the internet.
- The probe page loads zero external resources and makes exactly one
  request: the payload `POST` to the local server.
- No telemetry, no analytics, no update checks. Nothing leaves the
  machine, in either command.
- The payload is written to disk only with `--save`. Treat a saved
  payload as identifying data — it is, by construction.
- Audit your own exposure: point it at browsers and profiles you
  control, compare configurations, and check whether a privacy
  setting actually changed what a site can see.

## Tests

Full list of every test case: [TESTS.md](TESTS.md)

```bash
python3 -m unittest discover -s tests -t .
```

56/56 tests passing. Tests run fully offline: server tests use
ephemeral loopback ports and synthetic payloads, and a markup test
asserts the probe page contains no external URLs or resource
references.

## Project layout

```text
ghostprint/
  signals.py   signal definitions, entropy heuristics, analysis, report rendering
  page.py      the inline probe page (HTML/JS, zero external requests)
  server.py    loopback-only HTTP server, payload validation
  cli.py       serve / analyze commands
examples/
  synthetic-payload.json   invented payload for offline analysis
tests/
  test_signals.py
  test_server.py
  test_cli.py
```

## Roadmap

- Compare mode: diff two saved payloads to verify a browser setting
  actually changed the fingerprint
- Client Hints (`navigator.userAgentData`) and media/speech-voice
  enumeration signals
- Stability check: re-probe across restarts to report which signals
  are stable identifiers vs session noise

Found a bug? DM `80qo` on Discord.

---

Built by EityQ. Discord: `80qo`
