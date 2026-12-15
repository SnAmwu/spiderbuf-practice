from __future__ import annotations

import importlib.util
import hashlib
import io
import json
import pathlib
import shlex
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock


SERVER_PATH = pathlib.Path(__file__).with_name("server.py")


def _load_server():
    spec = importlib.util.spec_from_file_location("ios_device_server_under_test", SERVER_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class IosDeviceServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = _load_server()

    def test_split_host_port_and_bounds(self):
        split = self.server._split_host_port
        self.assertEqual(split("127.0.0.1:27146"), ("127.0.0.1", 27146))
        self.assertEqual(split("[::1]:27045"), ("::1", 27045))
        for bad in ("127.0.0.1", "127.0.0.1:0", "127.0.0.1:65536"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                split(bad)

    def test_udid_is_fail_closed(self):
        mux = mock.Mock()
        mux.device_list.return_value = [SimpleNamespace(udid="other-phone")]
        with mock.patch.object(self.server, "Usbmux", return_value=mux), \
             mock.patch.object(self.server, "IOS_DEVICE_UDID", "wanted-phone"):
            with self.assertRaisesRegex(RuntimeError, "目标 iPhone"):
                self.server._udid()

    def test_udid_rejects_unique_and_ambiguous_prefixes(self):
        for devices in (["phone-001"], ["phone-001", "phone-002"]):
            mux = mock.Mock()
            mux.device_list.return_value = [SimpleNamespace(udid=value) for value in devices]
            with self.subTest(devices=devices), \
                 mock.patch.object(self.server, "Usbmux", return_value=mux), \
                 mock.patch.object(self.server, "IOS_DEVICE_UDID", "phone-"):
                with self.assertRaises(RuntimeError):
                    self.server._udid()

    def test_ssh_key_rejection_never_attempts_root_password(self):
        key = object()
        auth_error = self.server.paramiko.ssh_exception.AuthenticationException("rejected")
        with mock.patch.object(
            self.server.paramiko.Ed25519Key, "from_private_key_file", return_value=key,
        ), mock.patch.object(
            self.server, "_connect_usbmux_ssh", side_effect=auth_error,
        ) as connect:
            with self.assertRaisesRegex(RuntimeError, "密钥被拒"):
                self.server._ssh_client(retries=1)
        self.assertEqual(connect.call_count, 1)
        self.assertEqual(connect.call_args.args, ("root",))
        self.assertIs(connect.call_args.kwargs["pkey"], key)
        self.assertNotIn("password", connect.call_args.kwargs)

    def test_relay_maps_host_port_to_fixed_device_port(self):
        popen = mock.Mock()
        with mock.patch.object(self.server, "FRIDA_REMOTE", "127.0.0.1:27146"), \
             mock.patch.object(self.server, "FRIDA_DEVICE_PORT", 27045), \
             mock.patch.object(self.server, "_udid", return_value="phone-001"), \
             mock.patch.object(self.server, "_port_open", side_effect=[False, False, True]), \
             mock.patch.object(self.server.subprocess, "Popen", popen), \
             mock.patch.object(self.server.time, "sleep"):
            self.server._ensure_frida_relay()
        argv = popen.call_args.args[0]
        self.assertEqual(
            argv[-5:], ["-u", "phone-001", "relay", "27146", "27045"]
        )
        self.assertEqual(popen.call_args.kwargs["stdin"], self.server.subprocess.DEVNULL)
        self.assertEqual(popen.call_args.kwargs["stdout"], self.server.subprocess.DEVNULL)
        self.assertEqual(popen.call_args.kwargs["stderr"], self.server.subprocess.DEVNULL)

    def test_existing_local_listener_does_not_bypass_udid_validation(self):
        with mock.patch.object(self.server, "FRIDA_REMOTE", "127.0.0.1:27146"), \
             mock.patch.object(self.server, "_udid", side_effect=RuntimeError("target missing")) as udid, \
             mock.patch.object(self.server, "_port_open") as port_open, \
             mock.patch.object(self.server.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(RuntimeError, "target missing"):
                self.server._ensure_frida_relay()
        udid.assert_called_once_with()
        port_open.assert_not_called()
        popen.assert_not_called()

    def test_remote_frida_address_does_not_start_local_relay(self):
        with mock.patch.object(self.server, "FRIDA_REMOTE", "10.0.0.2:27045"), \
             mock.patch.object(self.server.subprocess, "Popen") as popen:
            with self.assertRaisesRegex(RuntimeError, "loopback"):
                self.server._ensure_frida_relay()
        popen.assert_not_called()

    def test_relay_can_take_more_than_legacy_five_seconds_to_listen(self):
        process = mock.Mock()
        process.poll.return_value = None
        port_states = [False, False] + [False] * 25 + [True]
        with mock.patch.object(self.server, "FRIDA_REMOTE", "127.0.0.1:27146"), \
             mock.patch.object(self.server, "FRIDA_DEVICE_PORT", 27045), \
             mock.patch.object(self.server, "_udid", return_value="phone-001"), \
             mock.patch.object(self.server, "_port_open", side_effect=port_states) as port_open, \
             mock.patch.object(self.server.subprocess, "Popen", return_value=process), \
             mock.patch.object(self.server.time, "sleep"), \
             mock.patch.object(self.server.time, "monotonic", return_value=0):
            self.server._ensure_frida_relay()
        self.assertGreater(port_open.call_count, 27)
        process.terminate.assert_not_called()

    def test_relay_timeout_terminates_the_process_it_started(self):
        process = mock.Mock()
        process.poll.return_value = None
        with mock.patch.object(self.server, "FRIDA_REMOTE", "127.0.0.1:27146"), \
             mock.patch.object(self.server, "FRIDA_DEVICE_PORT", 27045), \
             mock.patch.object(self.server, "FRIDA_RELAY_TIMEOUT", 0.2), \
             mock.patch.object(self.server, "_udid", return_value="phone-001"), \
             mock.patch.object(self.server, "_port_open", return_value=False), \
             mock.patch.object(self.server.subprocess, "Popen", return_value=process), \
             mock.patch.object(self.server.time, "sleep"), \
             mock.patch.object(self.server.time, "monotonic", side_effect=[0, 0.1, 0.21]):
            with self.assertRaisesRegex(RuntimeError, "0s \u5185\u672a\u76d1\u542c"):
                self.server._ensure_frida_relay()
        process.terminate.assert_called_once_with()
        process.wait.assert_called_once_with(timeout=2)

    def test_watchdog_times_out(self):
        started = time.monotonic()
        with self.assertRaises(TimeoutError):
            self.server._laohe_call_with_timeout(lambda: time.sleep(0.1), 0.01, "test")
        self.assertLess(time.monotonic() - started, 0.08)

    def test_existing_remote_frida_device_is_reused(self):
        device = mock.Mock(id="socket@127.0.0.1:27146")
        manager = mock.Mock()
        manager.enumerate_devices.return_value = [device]
        with mock.patch.object(self.server, "FRIDA_REMOTE", "127.0.0.1:27146"), \
             mock.patch.object(self.server, "_ensure_frida_relay") as ensure_relay, \
             mock.patch.object(self.server.frida, "get_device_manager", return_value=manager), \
             mock.patch.object(
                 self.server,
                 "_laohe_call_with_timeout",
                 side_effect=lambda fn, timeout, label: fn(),
             ):
            self.assertIs(self.server._frida_device(), device)
        ensure_relay.assert_called_once_with()
        device.enumerate_processes.assert_called_once_with()
        manager.add_remote_device.assert_not_called()

    def test_ios_info_keeps_usb_summary_when_ssh_auth_fails(self):
        with mock.patch.object(
            self.server,
            "_munian_lockdown_summary",
            return_value="---usb---\niPhone / iPhone 7 Plus / iOS 15.8.8",
        ), mock.patch.object(
            self.server,
            "_ssh_client",
            side_effect=RuntimeError("key rejected"),
        ):
            result = self.server.ios_info()
        self.assertIn("iPhone 7 Plus", result)
        self.assertIn("[降级] RuntimeError: key rejected", result)
        self.assertIn("SSH/SFTP/apt 暂不可用", result)

    def test_ios_info_process_probe_does_not_match_its_own_shell(self):
        client = mock.Mock()
        conn = mock.Mock()
        stdout = mock.Mock()
        stderr = mock.Mock()
        stdout.read.return_value = b"coreservd ok\n"
        stderr.read.return_value = b""
        client.exec_command.return_value = (mock.Mock(), stdout, stderr)
        with mock.patch.object(
            self.server,
            "_munian_lockdown_summary",
            return_value="---usb---\nphone",
        ), mock.patch.object(
            self.server,
            "_ssh_client",
            return_value=(client, conn),
        ):
            result = self.server.ios_info()
        command = client.exec_command.call_args.args[0]
        self.assertIn("ps -axo pid,user,comm", command)
        self.assertNotIn("ps aux", command)
        self.assertIn("coreservd ok", result)
        client.close.assert_called_once_with()
        conn.close.assert_called_once_with()

    def test_lockdown_summary_exposes_only_diagnostic_fields(self):
        device = mock.Mock()
        device.device_info.return_value = {
            "DeviceName": "Test iPhone",
            "ProductType": "iPhone9,4",
            "ProductVersion": "15.8.8",
            "BuildVersion": "19H422",
            "CPUArchitecture": "arm64",
            "InternationalMobileEquipmentIdentity": "must-not-leak",
        }
        device.get_value.return_value = "iPhone 7 Plus"
        with mock.patch.object(self.server, "_udid", return_value="phone-001"), \
             mock.patch.object(self.server, "Device", return_value=device):
            result = self.server._munian_lockdown_summary()
        self.assertIn("iPhone 7 Plus", result)
        self.assertIn("iOS 15.8.8 (19H422)", result)
        self.assertIn("UDID: phone-001", result)
        self.assertNotIn("must-not-leak", result)

    def test_diagnostics_rejects_unknown_action_without_touching_device(self):
        with mock.patch.object(self.server, "_udid") as udid:
            result = self.server.ios_diagnostics("delete_reports")
        self.assertIn("action 只接受", result)
        udid.assert_not_called()

    def test_diagnostics_syslog_is_udid_locked_and_bounded(self):
        completed = {
            "returncode": -15,
            "lines": ["literal [x] line"],
            "stderr": "",
            "stop_reason": "timeout",
            "truncated": False,
        }
        with mock.patch.object(self.server, "_udid", return_value="phone-001"), \
             mock.patch.object(self.server, "_run_pmd3_text", return_value=completed) as run:
            raw = self.server.ios_diagnostics(
                "syslog", filter="[x]", duration=2, limit=3
            )
        payload = json.loads(raw)
        self.assertEqual(payload["action"], "syslog")
        self.assertEqual(payload["udid"], "phone-001")
        self.assertEqual(payload["lines"], ["literal [x] line"])
        argv = run.call_args.args[0]
        self.assertIsInstance(argv, list)
        self.assertEqual(argv[-2:], ["--udid", "phone-001"])
        self.assertIn("live-old", argv)
        self.assertEqual(run.call_args.kwargs["literal_filter"], "[x]")
        self.assertEqual(run.call_args.kwargs["max_lines"], 3)
        self.assertEqual(run.call_args.kwargs["max_bytes"], 64 * 1024)
        self.assertTrue(run.call_args.kwargs["stop_at_limit"])

    def test_diagnostics_rejects_unbounded_or_control_text(self):
        for kwargs in (
            {"action": "syslog", "duration": 16},
            {"action": "syslog", "limit": 0},
            {"action": "syslog", "filter": "bad\nfilter"},
            {"action": "pcap", "packet_count": 101, "output_path": "C:\\capture.pcap"},
        ):
            with self.subTest(kwargs=kwargs), mock.patch.object(self.server, "_udid") as udid:
                result = self.server.ios_diagnostics(**kwargs)
                self.assertTrue(result.startswith("[错误]"), result)
                udid.assert_not_called()

    def test_diagnostics_crash_list_filters_noise_and_sorts_recent(self):
        completed = {
            "returncode": 0,
            "lines": [
                "/Target-2026-08-30-010101.ips",
                "/Analytics-Daily-2026-09-05-010101.ips.ca.synced",
                "/JetsamEvent-2026-09-04-020202.ips",
                "/Target-2026-09-03-030303.ips.forced-by-corea",
                "/DiagnosticLogs",
            ],
            "stderr": "",
            "stop_reason": "exit",
            "truncated": False,
        }
        with mock.patch.object(self.server, "_udid", return_value="phone-001"), \
             mock.patch.object(self.server, "_run_pmd3_text", return_value=completed):
            raw = self.server.ios_diagnostics("crash_list", limit=2)
        payload = json.loads(raw)
        self.assertEqual(payload["items"], [
            "/JetsamEvent-2026-09-04-020202.ips",
            "/Target-2026-09-03-030303.ips.forced-by-corea",
        ])
        self.assertEqual(payload["count"], 2)

    def test_diagnostics_pcap_refuses_existing_destination_before_device_access(self):
        with tempfile.TemporaryDirectory() as tmp:
            destination = pathlib.Path(tmp) / "capture.pcap"
            destination.write_bytes(b"keep")
            with mock.patch.object(self.server, "_udid") as udid, \
                 mock.patch.object(self.server, "_run_pmd3_capture") as capture:
                result = self.server.ios_diagnostics(
                    "pcap", output_path=str(destination), packet_count=1
                )
            self.assertIn("已存在", result)
            self.assertEqual(destination.read_bytes(), b"keep")
            udid.assert_not_called()
            capture.assert_not_called()

    def test_diagnostics_pcap_returns_path_size_hash_and_discards_stdout(self):
        payload_bytes = b"pcap-test-bytes"

        def complete_capture(argv, timeout):
            part = pathlib.Path(argv[argv.index("--out") + 1])
            part.write_bytes(payload_bytes)
            return {"returncode": 0, "stderr": "", "stop_reason": "exit"}

        with tempfile.TemporaryDirectory() as tmp:
            destination = pathlib.Path(tmp) / "capture.pcap"
            with mock.patch.object(self.server, "_udid", return_value="phone-001"), \
                 mock.patch.object(
                     self.server, "_run_pmd3_capture", side_effect=complete_capture
                 ) as capture:
                raw = self.server.ios_diagnostics(
                    "pcap", output_path=str(destination), packet_count=3,
                    process="Moyi", duration=2,
                )
            payload = json.loads(raw)
            self.assertEqual(payload["path"], str(destination.resolve()))
            self.assertEqual(payload["bytes"], len(payload_bytes))
            self.assertEqual(payload["sha256"], hashlib.sha256(payload_bytes).hexdigest())
            self.assertEqual(destination.read_bytes(), payload_bytes)
            argv = capture.call_args.args[0]
            self.assertEqual(argv[argv.index("--count") + 1], "3")
            self.assertEqual(argv[argv.index("--process") + 1], "Moyi")
            self.assertEqual(argv[-2:], ["--udid", "phone-001"])

    def test_diagnostics_pcap_timeout_removes_placeholder_and_partial(self):
        def timeout_capture(argv, timeout):
            pathlib.Path(argv[argv.index("--out") + 1]).write_bytes(b"partial")
            return {"returncode": -15, "stderr": "", "stop_reason": "timeout"}

        with tempfile.TemporaryDirectory() as tmp:
            destination = pathlib.Path(tmp) / "capture.pcap"
            with mock.patch.object(self.server, "_udid", return_value="phone-001"), \
                 mock.patch.object(
                     self.server, "_run_pmd3_capture", side_effect=timeout_capture
                 ):
                result = self.server.ios_diagnostics(
                    "pcap", output_path=str(destination), packet_count=1, duration=1
                )
            self.assertIn("超时", result)
            self.assertFalse(destination.exists())
            self.assertEqual(list(pathlib.Path(tmp).glob("capture.pcap.part-*")), [])

    def test_pmd3_capture_routes_stdout_to_devnull(self):
        process = mock.Mock()
        process.poll.return_value = 0
        process.stderr = io.BytesIO(b"")
        with mock.patch.object(
            self.server.subprocess, "Popen", return_value=process
        ) as popen:
            result = self.server._run_pmd3_capture(["python", "pcap"], 1)
        self.assertEqual(result["stop_reason"], "exit")
        self.assertEqual(
            popen.call_args.kwargs["stdout"], self.server.subprocess.DEVNULL
        )
        self.assertEqual(
            popen.call_args.kwargs["stdin"], self.server.subprocess.DEVNULL
        )

    def test_diagnostic_termination_escalates_only_its_child(self):
        process = mock.Mock()
        process.poll.return_value = None
        process.wait.side_effect = [TimeoutError("slow"), None]
        self.server._terminate_diagnostic_process(process)
        process.terminate.assert_called_once_with()
        process.kill.assert_called_once_with()
        self.assertEqual(process.wait.call_count, 2)

    def test_frida_timeout_keeps_later_calls_fail_closed_until_worker_exits(self):
        entered = threading.Event()
        release = threading.Event()
        remote = mock.Mock()
        manager = mock.Mock()

        def block_enumeration():
            entered.set()
            release.wait(1)
            return []

        manager.enumerate_devices.side_effect = block_enumeration
        manager.add_remote_device.return_value = remote
        try:
            with mock.patch.object(self.server, "FRIDA_CONNECT_TIMEOUT", 0.02), \
                 mock.patch.object(self.server, "_ensure_frida_relay"), \
                 mock.patch.object(self.server.frida, "get_device_manager", return_value=manager):
                with self.assertRaisesRegex(RuntimeError, "超过"):
                    self.server._frida_device()
                self.assertTrue(entered.is_set())
                started = time.monotonic()
                with self.assertRaisesRegex(RuntimeError, "上一轮 frida 握手仍在阻塞"):
                    self.server._frida_device()
                self.assertLess(time.monotonic() - started, 0.08)
        finally:
            release.set()
            for _ in range(100):
                if self.server._FRIDA_CONNECT_LOCK.acquire(blocking=False):
                    self.server._FRIDA_CONNECT_LOCK.release()
                    break
                time.sleep(0.005)
            else:
                self.fail("Frida worker did not release the connection lock")

    def test_apt_search_quotes_shell_metacharacters(self):
        query = "x'; reboot #"
        with mock.patch.object(self.server, "ios_ssh", return_value="ok") as ios_ssh:
            self.assertEqual(self.server.ios_apt_search(query), "ok")
        command = ios_ssh.call_args.args[0]
        self.assertEqual(command, f"apt-cache search {shlex.quote(query)} 2>&1 | head -80")

    def test_package_mutations_reject_non_package_text(self):
        with mock.patch.object(self.server, "ios_ssh") as ios_ssh:
            result = self.server.ios_apt_install("pkg; reboot")
        self.assertIn("非法 Debian 包名", result)
        ios_ssh.assert_not_called()

    def test_apt_source_remove_cleans_hashed_and_legacy_names(self):
        url = "https://repo.example/"
        with mock.patch.object(self.server, "ios_ssh", return_value="ok") as ios_ssh:
            self.assertEqual(self.server.ios_apt_sources(remove=url), "ok")
        command = ios_ssh.call_args.args[0]
        digest = self.server.hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
        self.assertIn(digest, command)
        self.assertIn("https___repo_example_.list", command)

    def test_push_closes_sftp_after_transfer_error(self):
        client = mock.Mock()
        conn = mock.Mock()
        sftp = mock.Mock()
        sftp.put.side_effect = RuntimeError("copy failed")
        client.open_sftp.return_value = sftp
        with mock.patch.object(self.server.os.path, "exists", return_value=True), \
             mock.patch.object(self.server, "_ssh_client", return_value=(client, conn)):
            result = self.server.ios_push("input.bin", "/var/tmp/input.bin")
        self.assertIn("copy failed", result)
        sftp.close.assert_called_once_with()
        client.close.assert_called_once_with()
        conn.close.assert_called_once_with()

    def test_pull_removes_partial_file_after_transfer_error(self):
        client = mock.Mock()
        conn = mock.Mock()
        sftp = mock.Mock()

        def fail_after_partial(remote_path, local_path):
            pathlib.Path(local_path).write_bytes(b"partial")
            raise RuntimeError("download failed")

        sftp.get.side_effect = fail_after_partial
        client.open_sftp.return_value = sftp
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.object(self.server, "_ssh_client", return_value=(client, conn)), \
             mock.patch.object(self.server.secrets, "token_hex", return_value="abcd"):
            destination = pathlib.Path(tmp) / "artifact.bin"
            result = self.server.ios_pull("/var/tmp/artifact.bin", str(destination))
            partial = pathlib.Path(str(destination) + ".part-abcd")
            self.assertFalse(destination.exists())
            self.assertFalse(partial.exists())
        self.assertIn("download failed", result)
        sftp.close.assert_called_once_with()

    def test_frida_failure_delegates_to_owned_runtime_without_parent_target_kill(self):
        device = mock.Mock()
        runtime = mock.Mock()
        runtime.dispatch.return_value = {"ok": False, "error": {"code": "E_ATTACH_FIXTURE"}, "handle": "fixture"}
        with mock.patch.object(self.server, "_frida_device", return_value=device) as direct, \
             mock.patch("tools.ios_frida_runtime.runtime_for", return_value=runtime):
            result = self.server.ios_frida("com.example.app", "send('x')")
        self.assertEqual(json.loads(result)["error"]["code"], "E_ATTACH_FIXTURE")
        direct.assert_not_called()
        device.spawn.assert_not_called()
        device.kill.assert_not_called()
        runtime.dispatch.assert_called_once()

    def test_wait_is_bounded_before_connecting(self):
        with mock.patch.object(self.server, "_frida_device") as connect, \
             mock.patch("tools.ios_frida_runtime.NativeWorker") as worker:
            result = self.server.ios_frida("com.example.app", "send('x')", wait=301)
        self.assertFalse(json.loads(result)["ok"])
        self.assertEqual(json.loads(result)["error"]["type"], "ValueError")
        connect.assert_not_called()
        worker.assert_not_called()

    def test_setup_auth_checks_remote_exit_status_and_hides_password(self):
        client = mock.MagicMock()
        conn = mock.Mock()
        upload_sftp = mock.MagicMock()
        cleanup_sftp = mock.MagicMock()
        client.open_sftp.side_effect = [upload_sftp, cleanup_sftp]

        stdin = mock.MagicMock()
        stdout = mock.MagicMock()
        stderr = mock.MagicMock()
        stdout.read.return_value = b"sudo: authentication failed\n"
        stderr.read.return_value = b""
        stdout.channel.recv_exit_status.return_value = 1
        client.exec_command.return_value = (stdin, stdout, stderr)

        with tempfile.TemporaryDirectory() as tmp:
            pubkey = pathlib.Path(tmp) / "id_ios.pub"
            pubkey.write_text("ssh-ed25519 AAAATEST host", encoding="utf-8")
            with mock.patch.object(self.server, "PUBKEY_PATH", str(pubkey)), \
                 mock.patch.object(self.server, "_ssh_password_client", return_value=(client, conn)), \
                 mock.patch.object(self.server.secrets, "token_hex", return_value="abcd"):
                result = self.server.ios_setup_auth("super-secret")

        command = client.exec_command.call_args.args[0]
        self.assertIn(self.server.ROOTLESS_PATH, command)
        self.assertIn("sudo -S", command)
        self.assertNotIn("super-secret", command)
        self.assertIn("远端退出码 1", result)
        stdin.write.assert_called_once_with("super-secret\n")
        cleanup_sftp.remove.assert_called_once_with("/var/tmp/ios_setup_auth-abcd.sh")
        client.close.assert_called_once_with()
        conn.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
