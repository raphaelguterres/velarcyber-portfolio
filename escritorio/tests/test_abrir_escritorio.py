import io
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import MagicMock, call, patch

from escritorio import abrir_escritorio as launcher


class OfficeLauncherTests(unittest.TestCase):
    def test_both_ports_use_loopback_with_existing_host_key_alias(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "private.env"
            identity = Path(directory) / "key"
            identity.touch()
            config.write_text(
                f"SSH_HOST=known.example\nSSH_PRIVATE_HOST=private.example\n"
                f"SSH_USER=operator\nSSH_IDENTITY={identity}\n",
                encoding="utf-8",
            )
            with patch.object(launcher, "SETTINGS", config):
                command = launcher.ssh_command(include_zabbix=True)

        self.assertEqual(command[-1], "private.example")
        self.assertIn("HostKeyAlias=known.example", command)
        self.assertIn("StrictHostKeyChecking=yes", command)
        self.assertEqual(
            [command[index + 1] for index, argument in enumerate(command) if argument == "-L"],
            ["127.0.0.1:8781:127.0.0.1:8781", "127.0.0.1:18080:127.0.0.1:18080"],
        )

    def test_paineis_verify_checks_both_without_opening_browser(self):
        tunnel = MagicMock()
        tunnel.__enter__.return_value = tunnel
        tunnel.poll.return_value = None
        output = io.StringIO()
        with (
            patch.object(launcher, "ssh_command", return_value=["ssh"]) as command,
            patch.object(launcher, "read_office", return_value={}),
            patch.object(launcher, "check_zabbix") as check,
            patch.object(launcher.subprocess, "Popen", return_value=tunnel),
            patch.object(launcher.socket, "socket") as port,
            patch.object(launcher.webbrowser, "open") as browser,
            patch("sys.argv", ["abrir_escritorio.py", "--paineis", "--verificar"]),
            redirect_stdout(output),
        ):
            port.return_value.__enter__.return_value.connect_ex.return_value = 1
            self.assertEqual(launcher.main(), 0)

        command.assert_called_once_with(True)
        check.assert_called_once_with(tunnel)
        browser.assert_not_called()
        tunnel.terminate.assert_called_once_with()
        self.assertIn(launcher.URL, output.getvalue())
        self.assertIn(launcher.ZABBIX_URL, output.getvalue())

    def test_zabbix_check_requires_login_form_and_closes_connection(self):
        tunnel = MagicMock()
        tunnel.poll.return_value = None
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.read.side_effect = [b"<title>Zabbix</title>", b'<title>Zabbix</title><input name="password">']
        with (
            patch.object(launcher, "HTTPConnection") as connection,
            patch.object(launcher.time, "sleep"),
        ):
            connection.return_value.getresponse.return_value = response
            launcher.check_zabbix(tunnel)

        self.assertEqual(response.read.call_count, 2)
        self.assertEqual(connection.return_value.close.call_count, 2)
        connection.return_value.request.assert_has_calls([call("GET", "/"), call("GET", "/")])

    def test_occupied_loopback_port_leaves_listener_alone(self):
        output = io.StringIO()
        with socket.socket() as listener:
            listener.bind((launcher.HOST, 0))
            listener.listen()
            port = listener.getsockname()[1]
            with (
                patch.object(launcher, "LOCAL_PORT", port),
                patch.object(launcher, "ssh_command", side_effect=AssertionError("SSH configuration read")),
                patch.object(launcher.subprocess, "Popen") as start_ssh,
                patch("sys.argv", ["abrir_escritorio.py"]),
                redirect_stderr(output),
            ):
                self.assertEqual(launcher.main(), 1)
            start_ssh.assert_not_called()
            with socket.create_connection((launcher.HOST, port), timeout=2):
                pass

        self.assertIn(f"porta local {port}", output.getvalue())
        self.assertIn("Escritório local ou outro túnel", output.getvalue())
        self.assertIn("alternativa IPv6", output.getvalue())

    def test_browser_failure_reports_url_and_keeps_tunnel_available(self):
        for error in (None, OSError("browser unavailable"), launcher.webbrowser.Error("no browser")):
            with self.subTest(error=error):
                self.check_browser_failure(error)

    def check_browser_failure(self, error):
        output = io.StringIO()
        tunnel = MagicMock()
        tunnel.__enter__.return_value = tunnel
        tunnel.poll.return_value = None
        tunnel.wait.return_value = 0
        with (
            patch.object(launcher, "ssh_command", return_value=["ssh"]),
            patch.object(launcher, "read_office", return_value={}),
            patch.object(launcher.subprocess, "Popen", return_value=tunnel),
            patch.object(launcher.socket, "socket") as port,
            patch.object(launcher.webbrowser, "open", return_value=False, side_effect=error),
            patch("sys.argv", ["abrir_escritorio.py"]),
            redirect_stdout(output),
        ):
            port.return_value.__enter__.return_value.connect_ex.return_value = 1
            self.assertEqual(launcher.main(), 0)

        self.assertIn(f"Abra manualmente {launcher.URL}/", output.getvalue())
        tunnel.wait.assert_called_once_with()
        tunnel.terminate.assert_called_once_with()
        self.assertLess(tunnel.method_calls.index(call.wait()), tunnel.method_calls.index(call.terminate()))
