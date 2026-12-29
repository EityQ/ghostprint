import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from ghostprint import cli
from tests.test_signals import EXAMPLE, synthetic


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


class TestCliBasics(unittest.TestCase):
    def test_version(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli(["--version"])
        self.assertEqual(ctx.exception.code, 0)

    def test_help_has_examples(self):
        out = io.StringIO()
        with redirect_stdout(out):
            with self.assertRaises(SystemExit) as ctx:
                cli.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("examples:", out.getvalue())
        self.assertIn("ghostprint serve", out.getvalue())

    def test_no_command_is_usage_error(self):
        code, out, _ = run_cli([])
        self.assertEqual(code, 2)
        self.assertIn("usage:", out)

    def test_bad_port_is_usage_error(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli(["serve", "--port", "99999"])
        self.assertEqual(ctx.exception.code, 2)

    def test_bad_timeout_is_usage_error(self):
        with self.assertRaises(SystemExit) as ctx:
            run_cli(["serve", "--timeout", "1"])
        self.assertEqual(ctx.exception.code, 2)


class TestAnalyzeCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_analyze_synthetic_example(self):
        code, out, _ = run_cli(["analyze", EXAMPLE])
        self.assertEqual(code, 0)
        self.assertIn("fingerprint exposure report", out)
        self.assertIn("combined uniqueness", out)

    def test_analyze_json_output(self):
        code, out, _ = run_cli(["analyze", EXAMPLE, "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["signal_count"], 13)
        self.assertIn("one_in_n_estimate", data)
        self.assertIn("caveats", data)

    def test_analyze_missing_file_exit_1_no_traceback(self):
        code, _, err = run_cli(
            ["analyze", os.path.join(self.tmp.name, "nope.json")])
        self.assertEqual(code, 1)
        self.assertIn("error:", err)
        self.assertNotIn("Traceback", err)

    def test_analyze_invalid_json_exit_1(self):
        path = self.write("bad.json", "{nope")
        code, _, err = run_cli(["analyze", path])
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", err)

    def test_analyze_no_signals_exit_1(self):
        path = self.write("empty.json", "{}")
        code, _, err = run_cli(["analyze", path])
        self.assertEqual(code, 1)
        self.assertIn("no recognisable", err)


class FakeServer(object):
    """Stand-in for GhostprintServer: no socket, canned payload."""

    payload_to_return = None

    def __init__(self, port=8765):
        self.port = port
        self.url = "http://127.0.0.1:%d/" % port

    def wait_for_payload(self, timeout=None):
        return self.payload_to_return


class TestServeCommand(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        FakeServer.payload_to_return = synthetic()

    def run_serve(self, extra=None):
        argv = ["serve", "--port", "8765"] + (extra or [])
        with mock.patch.object(cli, "GhostprintServer", FakeServer):
            return run_cli(argv)

    def test_serve_reports_and_does_not_save_by_default(self):
        code, out, err = self.run_serve()
        self.assertEqual(code, 0)
        self.assertIn("fingerprint exposure report", out)
        self.assertIn("127.0.0.1", err)
        self.assertEqual(os.listdir(self.tmp.name), [])

    def test_serve_save_writes_payload(self):
        path = os.path.join(self.tmp.name, "payload.json")
        code, _, err = self.run_serve(["--save", path])
        self.assertEqual(code, 0)
        with open(path, encoding="utf-8") as handle:
            self.assertEqual(json.load(handle), synthetic())
        self.assertIn("saved", err)

    def test_serve_json(self):
        code, out, _ = self.run_serve(["--json"])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["signal_count"], 13)

    def test_serve_timeout_exit_1(self):
        FakeServer.payload_to_return = None
        code, _, err = self.run_serve()
        self.assertEqual(code, 1)
        self.assertIn("no browser payload", err)

    def test_serve_bind_failure_exit_1(self):
        def boom(port=8765):
            raise OSError(98, "Address already in use")
        with mock.patch.object(cli, "GhostprintServer", boom):
            code, _, err = run_cli(["serve", "--port", "8765"])
        self.assertEqual(code, 1)
        self.assertIn("cannot bind", err)
        self.assertNotIn("Traceback", err)


if __name__ == "__main__":
    unittest.main()
