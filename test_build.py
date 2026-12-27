# FILE: test_build.py
import json
import os
import sys
from time import monotonic
import subprocess
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from threading import Thread
from unittest.mock import patch

import bridge


class BuildTests(unittest.TestCase):
    def setUp(self):
        bridge.startup_build.cache_clear()
        self.addCleanup(bridge.startup_build.cache_clear)
        checkout = patch.object(bridge, "ROOT")
        checkout.start().__truediv__.return_value.exists.return_value = True
        self.addCleanup(checkout.stop)
        command = patch("bridge._git_status")
        self.git = command.start()
        self.addCleanup(command.stop)
        self.header = b"# branch.oid " + b"abcde"*8 + b"\0# branch.head private-user\0"
        self.git.return_value = self.header

    def test_clean_dirty_and_private_output(self):
        self.assertEqual(bridge.startup_revision(), ("abcdeabcdeab", "clean"))
        self.git.return_value += b"# branch.upstream remote/private\0# branch.ab +? -?\0"
        self.assertEqual(bridge.startup_revision()[1], "clean")
        self.git.return_value += b"? /private/file\n# branch.oid fake\0"
        build = bridge.startup_build()
        self.assertEqual(build["state"], "dirty")
        self.assertNotIn("private", json.dumps(build) + bridge.startup_label(build))

    def test_invalid_output(self):
        for data in [b"", self.header[:-1], self.header + b"unexpected\0",
                     self.header.replace(b"abcde", b"ABCDE"),
                     self.header.replace(b"abcde", b"00000"),
                     self.header.replace(b"abcde", b"abc"),
                     self.header.replace(b"abcde", b"/path")]:
            with self.subTest(data=data):
                self.git.return_value = data
                self.assertEqual(bridge.startup_revision(), ("unknown", "unknown"))

    def test_missing_checkout_or_failed_git(self):
        for error in (FileNotFoundError(), subprocess.TimeoutExpired("git", 1.5),
                      subprocess.CalledProcessError(1, "git")):
            self.git.side_effect = error
            self.assertEqual(bridge.startup_revision(), ("unknown", "unknown"))
        bridge.ROOT.__truediv__.return_value.exists.return_value = False
        self.git.reset_mock()
        self.assertEqual(bridge.startup_revision(), ("unknown", "unknown"))
        self.git.assert_not_called()

    def test_startup_identity(self):
        first = bridge.startup_build()
        self.assertRegex(first["startupId"], r"^[a-f0-9]{16}$")
        self.assertRegex(first["started"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(first, bridge.startup_build())
        self.git.assert_called_once()
        bridge.startup_build.cache_clear()
        self.assertNotEqual(first["startupId"], bridge.startup_build()["startupId"])

    def test_http(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), bridge.Handler) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            port = server.server_port

            def request(*hosts):
                conn = HTTPConnection("127.0.0.1", port, timeout=3)
                try:
                    conn.putrequest("GET", "/api/build", skip_host=True)
                    for host in hosts:
                        conn.putheader("Host", host)
                    conn.endheaders()
                    response = conn.getresponse()
                    return response, response.read()
                finally:
                    conn.close()

            try:
                local = f"localhost:{port}"
                for hosts in [(), ("foreign.invalid",), (local, "foreign.invalid")]:
                    self.assertEqual(request(*hosts)[0].status, 403)
                self.git.assert_not_called()
                startup = bridge.startup_build()
                for host in [local, f"127.0.0.1:{port}"]:
                    response, data = request(host)
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.getheader("Cache-Control"), "no-store")
                    self.assertEqual(response.getheader("Content-Type"), "application/json")
                    self.assertEqual(json.loads(data), startup)
                    self.assertNotIn(b"private", data)
                self.git.assert_called_once()
            finally:
                server.shutdown()
                worker.join()


@unittest.skipUnless(os.name == "posix", "Uses POSIX pipes and process groups")
class BoundedStatusTests(unittest.TestCase):
    def run_stub(self, script):
        # Exercise real pipe reads and deadlines without changing Git or the checkout.
        spawn = subprocess.Popen

        def stub(args, **kwargs):
            self.args, self.options = args, kwargs
            kwargs.pop("cwd")
            self.child = spawn([sys.executable, "-I", "-B", "-c", script], **kwargs)
            return self.child

        with patch("bridge.subprocess.Popen", side_effect=stub), patch.object(bridge, "ROOT") as root:
            (root / ".git").exists.return_value = True
            result = bridge.startup_revision()
        self.assertIsNotNone(self.child.returncode)
        return result

    def test_fixed_command_and_environment(self):
        hostile = {"PATH": "/private/bin", "GIT_CONFIG_COUNT": "1",
                   "GIT_CONFIG_KEY_0": "core.fsmonitor", "GIT_CONFIG_VALUE_0": "/private",
                   "GIT_DIR": "/private", "HOME": "/private", "XDG_CONFIG_HOME": "/private",
                   "GIT_EXEC_PATH": "/private", "GIT_CONFIG_GLOBAL": "/private",
                   "LD_PRELOAD": "/private", "DYLD_INSERT_LIBRARIES": "/private"}
        with patch.dict(os.environ, hostile):
            result = self.run_stub(r"import os; os.write(1,b'# branch.oid '+b'a'*40+b'\0# branch.head main\0')")
        self.assertEqual(result, ("a"*12, "clean"))
        self.assertIn(self.args[0], ("/usr/bin/git", "/Library/Developer/CommandLineTools/usr/bin/git"))
        for arg in ("core.fsmonitor=false", "core.hooksPath=/dev/null", "--no-optional-locks"):
            self.assertIn(arg, self.args)
        self.assertFalse(self.options["shell"])
        env = self.options["env"]
        self.assertNotIn("/private", repr(env))
        self.assertNotIn("GIT_CONFIG_COUNT", env)
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], "/dev/null")
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertEqual(env["PATH"], "/usr/bin:/bin")

    def test_missing_system_git_never_retries_via_path(self):
        for platform, binary in (("darwin", "/Library/Developer/CommandLineTools/usr/bin/git"),
                                 ("linux", "/usr/bin/git")):
            with patch.object(sys, "platform", platform), patch.object(bridge, "ROOT") as root, \
                    patch("bridge.subprocess.Popen", side_effect=FileNotFoundError) as spawn:
                (root / ".git").exists.return_value = True
                self.assertEqual(bridge.startup_revision(), ("unknown", "unknown"))
                spawn.assert_called_once()
                self.assertEqual(spawn.call_args.args[0][0], binary)

    def test_byte_ceiling(self):
        script = r"import sys; h=b'# branch.oid '+b'a'*40+b'\0# branch.head main\0? '; "
        script += r"sys.stdout.buffer.write(h+b'x'*(%d-len(h)-1)+b'\0')"
        self.assertEqual(self.run_stub(script % bridge._STATUS_LIMIT), ("a"*12, "dirty"))
        self.assertEqual(self.run_stub(script % (bridge._STATUS_LIMIT + 1)), ("unknown", "unknown"))

    def test_deadline_covers_open_and_closed_pipe(self):
        for script in ("import time; time.sleep(10)", "import os,time; os.close(1); time.sleep(10)"):
            start = monotonic()
            with patch.object(bridge, "_STATUS_TIMEOUT", 0.2):
                self.assertEqual(self.run_stub(script), ("unknown", "unknown"))
            self.assertLess(monotonic() - start, 1.5)

    def test_nonzero_exit_discards_valid_output(self):
        script = r"import os; os.write(1,b'# branch.oid '+b'a'*40+b'\0# branch.head main\0'); os._exit(1)"
        self.assertEqual(self.run_stub(script), ("unknown", "unknown"))
