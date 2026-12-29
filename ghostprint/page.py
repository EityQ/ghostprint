"""The fingerprint collection page, served inline by the local server.

Zero external requests by construction: no external scripts, styles,
fonts, or images - everything is in this one document, and the only
network call the script makes is a POST back to the same local origin
(/collect). Tests assert no external URLs appear in this markup.
"""

PAGE_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ghostprint - local fingerprint audit</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 2rem auto;
         max-width: 42rem; padding: 0 1rem; line-height: 1.5;
         color: #1a1a1a; background: #fafafa; }
  code { background: #eee; padding: 0.1em 0.3em; border-radius: 3px; }
  #status { font-weight: 600; }
</style>
</head>
<body>
<h1>ghostprint</h1>
<p>This page measures the fingerprint signals your browser exposes to
any website you visit, and sends them <strong>only</strong> to the
ghostprint process running on your own machine
(<code>127.0.0.1</code>). Nothing leaves this computer, and the page
loads no external resources.</p>
<p id="status">Collecting signals...</p>
<p>When it finishes, switch back to your terminal for the report.
You can close this tab afterwards.</p>
<script>
"use strict";

function hashString(str) {
  // FNV-1a 32-bit, hex. Stable identifier for comparison, not crypto.
  var h = 0x811c9dc5;
  for (var i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return ("0000000" + h.toString(16)).slice(-8);
}

function canvasHash() {
  try {
    var canvas = document.createElement("canvas");
    canvas.width = 280; canvas.height = 60;
    var ctx = canvas.getContext("2d");
    ctx.textBaseline = "top";
    ctx.font = "16px 'Arial'";
    ctx.fillStyle = "#f60";
    ctx.fillRect(0, 0, 280, 60);
    ctx.fillStyle = "#069";
    ctx.fillText("ghostprint canvas probe \\u2603", 4, 4);
    ctx.fillStyle = "rgba(102, 204, 0, 0.7)";
    ctx.fillText("ghostprint canvas probe \\u2603", 6, 22);
    ctx.beginPath();
    ctx.arc(240, 30, 18, 0, Math.PI * 2);
    ctx.fill();
    return hashString(canvas.toDataURL());
  } catch (e) { return null; }
}

function webglInfo() {
  try {
    var canvas = document.createElement("canvas");
    var gl = canvas.getContext("webgl") ||
             canvas.getContext("experimental-webgl");
    if (!gl) return { vendor: null, renderer: null };
    var ext = gl.getExtension("WEBGL_debug_renderer_info");
    if (!ext) {
      return { vendor: gl.getParameter(gl.VENDOR),
               renderer: gl.getParameter(gl.RENDERER) };
    }
    return {
      vendor: gl.getParameter(ext.UNMASKED_VENDOR_WEBGL),
      renderer: gl.getParameter(ext.UNMASKED_RENDERER_WEBGL)
    };
  } catch (e) { return { vendor: null, renderer: null }; }
}

function detectFonts() {
  // Canvas text-measurement probe: if rendering a string in
  // "Candidate, monospace" differs in width from plain monospace,
  // the candidate font is very likely installed.
  var candidates = [
    "Arial", "Arial Black", "Calibri", "Cambria", "Comic Sans MS",
    "Consolas", "Courier New", "Georgia", "Helvetica", "Impact",
    "Lucida Console", "Menlo", "Monaco", "Palatino", "Segoe UI",
    "Tahoma", "Times New Roman", "Trebuchet MS", "Verdana",
    "DejaVu Sans", "Liberation Sans", "Noto Sans", "Ubuntu",
    "Roboto", "Fira Code", "JetBrains Mono"
  ];
  try {
    var canvas = document.createElement("canvas");
    var ctx = canvas.getContext("2d");
    var probe = "mmmmmmmmmmlliWW@@123";
    ctx.font = "72px monospace";
    var baseline = ctx.measureText(probe).width;
    var found = [];
    candidates.forEach(function (name) {
      ctx.font = "72px '" + name + "', monospace";
      if (ctx.measureText(probe).width !== baseline) found.push(name);
    });
    return found;
  } catch (e) { return []; }
}

function audioHash(done) {
  try {
    var Ctx = window.OfflineAudioContext ||
              window.webkitOfflineAudioContext;
    if (!Ctx) return done(null);
    var ctx = new Ctx(1, 44100, 44100);
    var osc = ctx.createOscillator();
    osc.type = "triangle";
    osc.frequency.value = 10000;
    var comp = ctx.createDynamicsCompressor();
    osc.connect(comp);
    comp.connect(ctx.destination);
    osc.start(0);
    ctx.startRendering().then(function (buffer) {
      var data = buffer.getChannelData(0);
      var sum = 0;
      for (var i = 4500; i < 5000; i++) sum += Math.abs(data[i]);
      done(hashString(String(sum)));
    }).catch(function () { done(null); });
  } catch (e) { done(null); }
}

function collect(audio) {
  var gl = webglInfo();
  var tz = null;
  try {
    tz = Intl.DateTimeFormat().resolvedOptions().timeZone || null;
  } catch (e) { tz = null; }
  return {
    user_agent: navigator.userAgent || null,
    platform: navigator.platform || null,
    screen_width: window.screen ? screen.width : null,
    screen_height: window.screen ? screen.height : null,
    avail_width: window.screen ? screen.availWidth : null,
    avail_height: window.screen ? screen.availHeight : null,
    color_depth: window.screen ? screen.colorDepth : null,
    pixel_ratio: window.devicePixelRatio || null,
    timezone: tz,
    timezone_offset_minutes: new Date().getTimezoneOffset(),
    languages: navigator.languages ? Array.from(navigator.languages)
                                   : null,
    language: navigator.language || null,
    canvas_hash: canvasHash(),
    webgl_vendor: gl.vendor,
    webgl_renderer: gl.renderer,
    hardware_concurrency: navigator.hardwareConcurrency || null,
    device_memory: navigator.deviceMemory || null,
    touch_support: ("ontouchstart" in window) ||
                   (navigator.maxTouchPoints > 0),
    max_touch_points: navigator.maxTouchPoints || 0,
    plugin_count: navigator.plugins ? navigator.plugins.length : null,
    mime_type_count: navigator.mimeTypes
                     ? navigator.mimeTypes.length : null,
    fonts_detected: detectFonts(),
    audio_hash: audio
  };
}

audioHash(function (audio) {
  var payload = collect(audio);
  fetch("/collect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload)
  }).then(function (resp) {
    document.getElementById("status").textContent = resp.ok
      ? "Done. Your report is in the terminal. Nothing left this machine."
      : "The local server rejected the payload (status " +
        resp.status + "). Check the terminal.";
  }).catch(function () {
    document.getElementById("status").textContent =
      "Could not reach the local ghostprint server. Is it still running?";
  });
});
</script>
</body>
</html>
"""
