"""ghostprint command line interface.

  ghostprint serve            start the local probe server, open the
                              printed 127.0.0.1 URL in your browser,
                              get the exposure report in the terminal
  ghostprint analyze FILE     analyse a saved/synthetic payload JSON
                              offline, without the server

Everything stays on localhost. The fingerprint payload is written to
disk only when --save is passed explicitly.
"""

import argparse
import json
import sys

from . import __version__
from .server import GhostprintServer
from .signals import analyze, render_text


def _bounded_int(low, high, name):
    def parse(value):
        try:
            number = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError(
                "%s must be an integer" % name)
        if not low <= number <= high:
            raise argparse.ArgumentTypeError(
                "%s must be between %d and %d" % (name, low, high))
        return number
    return parse


def build_parser():
    parser = argparse.ArgumentParser(
        prog="ghostprint",
        description="Local-only browser/device fingerprint exposure "
        "analyzer. Serves a probe page on 127.0.0.1, collects the "
        "signals your browser exposes, and reports per-signal "
        "entropy estimates with reduction advice. Nothing leaves "
        "your machine.",
        epilog="examples:\n"
        "  ghostprint serve                 probe your browser "
        "(open the printed URL)\n"
        "  ghostprint serve --port 9000 --save payload.json\n"
        "  ghostprint analyze payload.json  re-analyse a saved "
        "payload offline\n"
        "  ghostprint analyze payload.json --json",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", action="version",
                        version="ghostprint %s" % __version__)
    sub = parser.add_subparsers(dest="command")

    serve = sub.add_parser(
        "serve",
        help="run the local probe server and report on your browser",
        description="Bind 127.0.0.1, serve the fingerprint probe "
        "page, wait for your browser to POST its signals back, then "
        "print the exposure report. The payload is kept in memory "
        "only unless --save is given.")
    serve.add_argument(
        "--port", type=_bounded_int(0, 65535, "port"), default=8765,
        help="local port to bind on 127.0.0.1 (default: 8765; "
        "0 picks a free port)")
    serve.add_argument(
        "--timeout", type=_bounded_int(5, 3600, "timeout"),
        default=300,
        help="seconds to wait for the browser (default: 300)")
    serve.add_argument(
        "--save", metavar="FILE", default=None,
        help="also save the raw fingerprint payload JSON to FILE "
        "(default: do not write it to disk)")
    serve.add_argument(
        "--json", action="store_true",
        help="print the report as JSON")

    analyze_cmd = sub.add_parser(
        "analyze",
        help="analyse a saved/synthetic payload JSON offline",
        description="Read a fingerprint payload JSON file (saved "
        "with serve --save, or synthetic) and print the same "
        "exposure report, with no server and no browser involved.")
    analyze_cmd.add_argument("input",
                             help="payload JSON file to analyse")
    analyze_cmd.add_argument(
        "--json", action="store_true",
        help="print the report as JSON")
    return parser


def _emit(report, as_json):
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        sys.stdout.write(render_text(report))


def cmd_serve(args):
    try:
        server = GhostprintServer(port=args.port)
    except OSError as exc:
        print("error: cannot bind 127.0.0.1:%d: %s"
              % (args.port, exc.strerror or exc), file=sys.stderr)
        return 1
    print("ghostprint probe server listening on %s" % server.url,
          file=sys.stderr)
    print("open that URL in the browser you want to audit; "
          "waiting up to %ds (Ctrl+C to stop)..." % args.timeout,
          file=sys.stderr)
    try:
        payload = server.wait_for_payload(timeout=args.timeout)
    except KeyboardInterrupt:
        print("\nerror: interrupted; no payload received",
              file=sys.stderr)
        return 1
    if payload is None:
        print("error: no browser payload received within %ds; "
              "did you open %s ?" % (args.timeout, server.url),
              file=sys.stderr)
        return 1
    if args.save:
        try:
            with open(args.save, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2)
                handle.write("\n")
        except OSError as exc:
            print("error: cannot write %s: %s" % (args.save, exc),
                  file=sys.stderr)
            return 1
        print("payload saved to %s" % args.save, file=sys.stderr)
    _emit(analyze(payload), args.json)
    return 0


def cmd_analyze(args):
    try:
        with open(args.input, "r", encoding="utf-8") as handle:
            text = handle.read()
    except OSError as exc:
        print("error: cannot read %s: %s" % (args.input, exc),
              file=sys.stderr)
        return 1
    try:
        payload = json.loads(text)
    except ValueError as exc:
        print("error: %s is not valid JSON: %s" % (args.input, exc),
              file=sys.stderr)
        return 1
    try:
        report = analyze(payload)
    except ValueError as exc:
        print("error: %s: %s" % (args.input, exc), file=sys.stderr)
        return 1
    _emit(report, args.json)
    return 0


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        return cmd_serve(args)
    if args.command == "analyze":
        return cmd_analyze(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
