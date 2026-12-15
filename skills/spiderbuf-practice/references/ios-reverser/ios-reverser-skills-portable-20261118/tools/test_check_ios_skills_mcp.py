from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


CHECKER_PATH = Path(__file__).with_name("check-ios-skills-mcp.py")
RULE_WRITER_PATH = Path(__file__).with_name("write-cursor-signature-rule.py")


class SkillResourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ios_skills_checker_tested", CHECKER_PATH)
        cls.checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.checker)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.container = Path(temporary.name)
        self.root = self.container / "ios-project"
        self.skill = self.root / ".claude" / "skills" / "ios-protocol-signature"
        self.skill.mkdir(parents=True)
        patcher = mock.patch.object(self.checker, "ROOT", self.root)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.checker.errors.clear()
        self.checker.checks = 0

    def write(self, relative, content):
        path = self.skill / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    @staticmethod
    def cases():
        return [{"id": 1, "scenario": "离线字段谱系", "prompt": "分析现有材料。", "expected": "保留证据缺口。"}]

    def assert_error(self, fragment):
        self.assertTrue(any(fragment in error for error in self.checker.errors), self.checker.errors)

    def test_cross_skill_links_and_nested_resources_are_valid(self):
        target = self.root / ".claude" / "skills" / "ios-recon" / "references" / "entry point.md"
        target.parent.mkdir(parents=True)
        target.write_text("local evidence", encoding="utf-8")
        self.write("assets/audit.md", "template")
        self.write(
            "references/guide.md",
            '[entry](../../ios-recon/references/entry%20point.md#flow)\n'
            '[audit](../assets/audit.md "local title")\n'
            '[same](#here)\n[remote](https://example.invalid/not-fetched)\n',
        )
        self.write("references/nested/detail.md", "[parent](../guide.md)")
        self.checker.check_skill_resources(self.skill)
        self.assertEqual(self.checker.errors, [])

    def test_reference_style_and_angle_bracket_links_are_checked(self):
        self.write("assets/audit form.md", "template")
        path = self.write("references/guide.md", "[form][audit]\n[audit]: <../assets/audit form.md>\n")
        self.checker.check_markdown_links(path, path.read_text(encoding="utf-8"))
        self.assertEqual(self.checker.errors, [])
        self.checker.check_markdown_links(path, "[bad]: <../assets/missing form.md>")
        self.assert_error("missing local Markdown link")

    def test_missing_local_link_is_rejected(self):
        self.write("assets/audit.md", "[missing](../references/missing.md)")
        self.checker.check_skill_resources(self.skill)
        self.assert_error("missing local Markdown link")

    def test_existing_link_outside_project_is_rejected(self):
        outside = self.container / "other-project" / "guide.md"
        outside.parent.mkdir()
        outside.write_text("outside", encoding="utf-8")
        path = self.write("references/guide.md", "")
        for target in ("../../../../../other-project/guide.md", "../../%2e%2e/../../other-project/guide.md"):
            with self.subTest(target=target):
                self.checker.errors.clear()
                self.checker.check_markdown_links(path, f"[outside]({target})")
                self.assert_error("escapes project")

    def test_nested_link_label_does_not_hide_project_escape(self):
        path = self.write("references/guide.md", "")
        for label in ("guide [v1]", "guide [v1 [draft]]"):
            with self.subTest(label=label):
                self.checker.errors.clear()
                self.checker.check_markdown_links(
                    path, f"[{label}](../../../../../other-project/missing.md)"
                )
                self.assert_error("escapes project")

    def test_encoded_hash_is_part_of_filename_before_fragment(self):
        path = self.write("references/guide.md", "")
        self.write("references/exists.md", "different target")
        self.checker.check_markdown_links(path, "[guide](exists.md%23missing.md)")
        self.assert_error("missing local Markdown link")
        self.checker.errors.clear()
        self.write("references/exists.md#missing.md", "intended target")
        self.checker.check_markdown_links(path, "[guide](exists.md%23missing.md#section)")
        self.assertEqual(self.checker.errors, [])

    def test_platform_terms_adjacent_to_chinese_are_rejected(self):
        for content in (
            "使用Play Integrity进行证明", "检查StrongBox密钥", "使用Android接口", "使用OAID作为ID",
        ):
            with self.subTest(content=content):
                self.checker.errors.clear()
                self.write("references/guide.md", content)
                self.checker.check_skill_resources(self.skill)
                self.assert_error("non-iOS mobile terms leaked")

    def test_wide_platform_terms_are_rejected_in_assets_and_references(self):
        for relative, term in (
            ("references/guide.md", "Play Integrity"),
            ("assets/audit.md", "StrongBox"),
            ("references/nested/other.md", "OAID"),
        ):
            with self.subTest(relative=relative):
                self.checker.errors.clear()
                self.write(relative, term)
                self.checker.check_skill_resources(self.skill)
                self.assert_error("non-iOS mobile terms leaked")
                (self.skill / relative).unlink()

    def test_bom_and_invalid_utf8_resources_are_rejected(self):
        for data, error in ((b"\xef\xbb\xbftext", "UTF-8 BOM"), (b"\xff", "invalid UTF-8")):
            with self.subTest(error=error):
                self.checker.errors.clear()
                self.write("assets/audit.md", data)
                self.checker.check_skill_resources(self.skill)
                self.assert_error(error)

    def test_valid_cases_are_discovered_in_prompts_and_references(self):
        content = json.dumps(self.cases(), ensure_ascii=False)
        self.write("test-prompts.json", content)
        self.write("references/enrollment-risk-cases.json", content)
        self.checker.check_skill_resources(self.skill)
        self.assertEqual(self.checker.errors, [])

    def test_bad_json_and_invalid_case_contracts_are_rejected(self):
        invalid = (
            ("{broken", "invalid case JSON"),
            ("{}", "non-empty list"),
            ("[]", "non-empty list"),
            ("[null]", "case must be an object"),
            (json.dumps([{**self.cases()[0], "id": True}]), "id must be an integer"),
            (json.dumps(self.cases() * 2), "duplicate case id"),
            (json.dumps([{**self.cases()[0], "expected": " "}]), "expected must be non-empty text"),
            (json.dumps([{**self.cases()[0], "prompt": 7}]), "prompt must be non-empty text"),
        )
        for content, error in invalid:
            with self.subTest(error=error):
                self.checker.errors.clear()
                self.write("test-prompts.json", content)
                self.checker.check_skill_resources(self.skill)
                self.assert_error(error)

    def test_json_escaped_platform_terms_are_rejected(self):
        data = self.cases()
        data[0]["prompt"] = "StrongBox"
        content = json.dumps(data).replace("StrongBox", "\\u0053trongBox")
        self.write("references/enrollment-risk-cases.json", content)
        self.checker.check_skill_resources(self.skill)
        self.assert_error("non-iOS mobile terms leaked")

    def test_old_skill_without_optional_resources_remains_valid(self):
        self.checker.check_skill_resources(self.skill)
        self.assertEqual(self.checker.errors, [])

    def test_resource_discovery_does_not_read_memory_business_or_binary_files(self):
        for path in (
            self.root / ".claude" / "memory" / "note.md",
            self.root / "projects" / "example" / "capture.json",
            self.skill / "scripts" / "not-a-reference.md",
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"\xff Play Integrity")
        self.write("assets/illustration.png", b"\xff StrongBox")
        self.write("references/guide.md", "[image](../assets/illustration.png)")
        self.checker.check_skill_resources(self.skill)
        self.assertEqual(self.checker.errors, [])

    def test_check_skills_checks_entry_links_and_optional_resources(self):
        memory = self.root / ".claude" / "memory"
        memory.mkdir(parents=True)
        (memory / "evidence.md").write_text("local", encoding="utf-8")
        self.write("SKILL.md", "---\nname: ios-protocol-signature\ndescription: local analysis\n---\n[[evidence]]\n[guide](references/missing.md)\n")
        self.write("assets/audit.md", "Play Integrity")
        with mock.patch.object(self.checker, "AUTHORITY", self.skill.parent), mock.patch.object(
            self.checker, "MEMORY", memory
        ), mock.patch.object(self.checker, "_LAOHE_EXPECTED_SKILLS", {"ios-protocol-signature": "S"}):
            self.checker.check_skills()
        self.assert_error("missing local Markdown link")
        self.assert_error("non-iOS mobile terms leaked")

    def test_portable_skill_command_rejects_literal_device_identity(self):
        path = self.skill / "SKILL.md"
        self.checker.check_skill_examples(path, "```powershell\ntidevice -u " + "a" * 40 + " list\n```\n")
        self.assert_error("hardcoded device identity in executable example")

    def test_hardware_breakpoint_requires_thread_instance(self):
        path = self.skill / "SKILL.md"
        self.checker.check_skill_examples(path, "| hook | `Thread.setHardwareBreakpoint(0, ptr(1))` |")
        self.assert_error("hardware breakpoint/watchpoint must use a Thread instance")

    def test_portable_identity_and_instance_api_are_accepted(self):
        self.checker.check_skill_examples(
            self.skill / "SKILL.md",
            '```powershell\ntidevice -u $env:IOS_DEVICE_UDID list\n```\n'
            '`Process.getThreadById(tid).setHardwareBreakpoint(0, address)`\n'
            'Historical device hash: ' + "b" * 40,
        )
        self.assertEqual(self.checker.errors, [])

    def test_example_guard_covers_common_markdown_and_identity_syntax(self):
        legacy = "a" * 40
        modern = "00000000-0000000000000001"
        for code in (
            f"~~~powershell\ntidevice -u {legacy} list\n~~~\n",
            f"`tidevice --udid={legacy} list`",
            f'```powershell\ntidevice --udid "{modern}" list\n```\n',
            f'```powershell\n$env:IOS_DEVICE_UDID = "{modern}"\n```\n',
        ):
            with self.subTest(syntax=code.splitlines()[0]):
                self.checker.errors.clear()
                self.checker.check_skill_examples(self.skill / "SKILL.md", code)
                self.assert_error("hardcoded device identity in executable example")

    def test_reference_examples_use_the_same_guard(self):
        self.write("references/guide.md", "`Thread.setHardwareBreakpoint(0, address)`")
        self.checker.check_skill_resources(self.skill)
        self.assert_error("hardware breakpoint/watchpoint must use a Thread instance")

    def test_crlf_reference_commands_are_checked(self):
        self.write("references/guide.md", "```powershell\r\ntidevice -u " + "a" * 40 + " list\r\n```\r\n")
        self.checker.check_skill_resources(self.skill)
        self.assert_error("hardcoded device identity in executable example")

    def test_spaced_thread_static_api_is_rejected(self):
        self.checker.check_skill_examples(
            self.skill / "SKILL.md", "```js\nThread . setHardwareBreakpoint(0, address);\n```\n"
        )
        self.assert_error("hardware breakpoint/watchpoint must use a Thread instance")


class RuleResourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ios_rules_checker_tested", CHECKER_PATH)
        cls.checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.checker)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        source_root = CHECKER_PATH.parent.parent
        for relative in (".claude/skills", ".cursor/rules"):
            shutil.copytree(source_root / relative, self.root / relative)
        for name in ("CLAUDE.md", "AGENTS.md"):
            shutil.copy2(source_root / name, self.root / name)
        for name, value in (
            ("ROOT", self.root),
            ("AUTHORITY", self.root / ".claude/skills"),
        ):
            patcher = mock.patch.object(self.checker, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.checker.errors.clear()
        self.checker.checks = 0

    def test_current_rules_have_resolvable_local_links(self):
        # This test validates real current links, not an incomplete temporary
        # checkout omitting project evidence referenced by CLAUDE.md.
        source_root = CHECKER_PATH.parent.parent
        with mock.patch.object(self.checker, "ROOT", source_root), mock.patch.object(
            self.checker, "AUTHORITY", source_root / ".claude/skills"
        ):
            self.checker.check_rules()
        self.assertEqual(self.checker.errors, [])

    def test_broken_links_in_each_rule_entrypoint_fail(self):
        for relative in (
            "CLAUDE.md", "AGENTS.md", ".cursor/rules/ios-reverser.mdc",
            ".cursor/rules/project-memory.mdc",
        ):
            with self.subTest(rule=relative):
                path = self.root / relative
                original = path.read_bytes()
                path.write_bytes(original + b"\n[audit fixture](missing-audit-target.md)\n")
                self.checker.errors.clear()
                self.checker.check_rules()
                self.assertTrue(any("missing local Markdown link" in error
                                    and str(path) in error
                                    and "missing-audit-target.md" in error
                                    for error in self.checker.errors), self.checker.errors)
                path.write_bytes(original)

    def test_versioned_project_directory_rule_is_pinned(self):
        path = self.root / "CLAUDE.md"
        original = path.read_bytes()
        path.write_bytes(original.replace(b"projects/<app>_<version>/", b"projects/<target>/"))
        self.checker.errors.clear()
        self.checker.check_rules()
        self.assertTrue(
            any("versioned project directory rule" in error for error in self.checker.errors),
            self.checker.errors,
        )


class McpTimeoutContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ios_timeout_checker_tested", CHECKER_PATH)
        cls.checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.checker)

    def setUp(self):
        self.checker.errors.clear()
        self.checker.checks = 0

    def test_finite_supported_windows_are_accepted(self):
        self.checker.check_frida_timeouts({"FRIDA_RELAY_TIMEOUT": "15", "FRIDA_CONNECT_TIMEOUT": "20.5"})
        self.assertEqual(self.checker.errors, [])

    def test_nonfinite_windows_are_rejected_for_each_stage(self):
        for key in ("FRIDA_RELAY_TIMEOUT", "FRIDA_CONNECT_TIMEOUT"):
            for value in ("inf", "-inf", "NaN", "1e309"):
                with self.subTest(stage=key, value=value):
                    self.checker.errors.clear()
                    env = {"FRIDA_RELAY_TIMEOUT": "20", "FRIDA_CONNECT_TIMEOUT": "20", key: value}
                    self.checker.check_frida_timeouts(env)
                    self.assertTrue(any(key in error for error in self.checker.errors), self.checker.errors)

    def test_missing_short_and_invalid_windows_are_rejected(self):
        for value in (None, "invalid", "14.9", -1, 0, {}):
            with self.subTest(value=value):
                self.checker.errors.clear()
                self.checker.check_frida_timeouts({"FRIDA_RELAY_TIMEOUT": value, "FRIDA_CONNECT_TIMEOUT": value})
                self.assertEqual(len(self.checker.errors), 2, self.checker.errors)

    def test_mcp_configuration_validation_calls_the_timeout_contract(self):
        # Read-only current configuration check; no MCP/device process is started.
        with mock.patch.object(self.checker, "check_frida_timeouts") as validate:
            self.checker.check_mcp_configs()
        validate.assert_called_once()
        self.assertIn("FRIDA_RELAY_TIMEOUT", validate.call_args.args[0])
        self.assertEqual(self.checker.errors, [])


class SignatureRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for attribute, path in (("checker", CHECKER_PATH), ("writer", RULE_WRITER_PATH)):
            spec = importlib.util.spec_from_file_location(f"ios_signature_rule_{attribute}_tested", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            setattr(cls, attribute, module)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / ".claude" / "skills" / "ios-protocol-signature" / "SKILL.md"
        self.destination = self.root / ".cursor" / "rules" / "reverse-signature-principles.mdc"
        self.source.parent.mkdir(parents=True)
        self.destination.parent.mkdir(parents=True)
        self.checker.errors.clear()
        self.checker.checks = 0

    @staticmethod
    def skill(description="iOS 设备注册、签名与传输层证据", body="读取当前引用。"):
        return f"---\nname: ios-protocol-signature\ndescription: {description}\n---\n\n{body}\n"

    @classmethod
    def malformed_sources(cls):
        valid = cls.skill()
        return {
            "missing_name": valid.replace("name: ios-protocol-signature\n", ""),
            "wrong_name": valid.replace("name: ios-protocol-signature", "name: ios-recon"),
            "empty_name": valid.replace("name: ios-protocol-signature", "name: "),
            "missing_description": "---\nname: ios-protocol-signature\n---\n正文\n",
            "empty_description": cls.skill(""),
            "whitespace_description": cls.skill("   "),
            "folded_description": cls.skill(">\n  设备注册\n  签名取证"),
            "literal_description": cls.skill("|\n  设备注册\n  签名取证"),
            "multiline_plain_description": cls.skill("设备注册\n  签名取证"),
            "utf8_bom": "\ufeff" + valid,
            "missing_frontmatter": "name: ios-protocol-signature\ndescription: 设备注册\n",
        }

    def test_description_change_invalidates_old_rule_and_accepts_regeneration(self):
        old_skill = self.skill("iOS 签名离线分析")
        new_skill = self.skill("iOS 注册谱系、App Attest 与签名离线分析")
        old_rule = self.writer.render_rule(old_skill)
        self.checker.check_signature_rule(new_skill, old_rule, self.destination)
        self.assertTrue(self.checker.errors, "Rule must not keep a retired Skill description")
        self.checker.errors.clear()
        self.checker.check_signature_rule(new_skill, self.writer.render_rule(new_skill), self.destination)
        self.assertEqual(self.checker.errors, [])

    def test_rendered_rule_references_current_skill_without_copying_historical_body(self):
        sentinel = "历史内容_本测试不得复制进客户端规则"
        skill = self.skill(body=sentinel)
        rendered = self.writer.render_rule(skill)
        self.assertIn(".claude/skills/ios-protocol-signature/SKILL.md", rendered)
        self.assertNotIn(sentinel, rendered)
        self.assertNotIn(".claude/memory/reverse-signature-principles.md", rendered)
        self.checker.check_signature_rule(skill, rendered, self.destination)
        self.assertEqual(self.checker.errors, [])

    def test_body_only_skill_change_also_invalidates_old_rule(self):
        old_skill = self.skill(body="设备证明尚未验证。")
        updated_skill = self.skill(body="设备证明须由当前样本取证。")
        self.checker.check_signature_rule(updated_skill, self.writer.render_rule(old_skill), self.destination)
        self.assertTrue(self.checker.errors, "Skill body changes must invalidate the recorded source version")
        self.checker.errors.clear()
        self.checker.check_signature_rule(updated_skill, self.writer.render_rule(updated_skill), self.destination)
        self.assertEqual(self.checker.errors, [])

    def test_description_is_json_quoted_and_preserves_chinese_quotes_and_backslashes(self):
        description = 'iOS 注册取证；验证 "字段" 与 C:\\evidence\\样本'
        rendered = self.writer.render_rule(self.skill(description))
        description_line = next(line for line in rendered.splitlines() if line.startswith("description:"))
        encoded = description_line.partition(":")[2].strip()
        self.assertTrue(encoded.startswith('"'), encoded)
        self.assertEqual(json.loads(encoded), description)
        self.assertIn("alwaysApply: false", rendered.splitlines())

    def test_successful_main_writes_current_chinese_rule_as_utf8_without_bom(self):
        skill = self.skill()
        self.source.write_bytes(skill.encode("utf-8"))
        self.destination.write_bytes(b"old rule")
        with mock.patch.object(self.writer, "SRC", self.source), mock.patch.object(
            self.writer, "DST", self.destination
        ):
            self.assertEqual(self.writer.main(), 0)
        data = self.destination.read_bytes()
        self.assertFalse(data.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\r\n", data)
        self.assertIn("设备注册", data.decode("utf-8"))
        self.checker.check_signature_rule(skill, data.decode("utf-8"), self.destination)
        self.assertEqual(self.checker.errors, [])

    def test_malformed_skill_sources_are_rejected_by_renderer(self):
        for case, source in self.malformed_sources().items():
            with self.subTest(case=case), self.assertRaises(ValueError):
                self.writer.render_rule(source)

    def test_malformed_skill_source_never_overwrites_existing_rule(self):
        original = "已有的可恢复规则\n".encode("utf-8")
        for case, skill in self.malformed_sources().items():
            with self.subTest(case=case):
                self.source.write_bytes(skill.encode("utf-8"))
                self.destination.write_bytes(original)
                with mock.patch.object(self.writer, "SRC", self.source), mock.patch.object(
                    self.writer, "DST", self.destination
                ):
                    self.assertEqual(self.writer.main(), 1)
                self.assertEqual(self.destination.read_bytes(), original)

    def test_missing_skill_source_never_overwrites_existing_rule(self):
        original = b"keep this existing rule\n"
        self.destination.write_bytes(original)
        with mock.patch.object(self.writer, "SRC", self.source), mock.patch.object(
            self.writer, "DST", self.destination
        ):
            self.assertEqual(self.writer.main(), 1)
        self.assertEqual(self.destination.read_bytes(), original)

    @unittest.skipUnless(sys.platform == "win32", "requires Windows PowerShell")
    def test_sync_without_required_writer_fails_before_creating_targets(self):
        fixture = self.root / "missing-writer-fixture"
        tools = fixture / "tools"
        tools.mkdir(parents=True)
        script = tools / "sync-claude-to-cursor.ps1"
        script.write_bytes(RULE_WRITER_PATH.with_name(script.name).read_bytes())

        result = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-File", str(script)],
            cwd=fixture,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=20,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )

        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(b"Missing required Skill rule writer", result.stdout)
        self.assertNotIn(b"Sync done", result.stdout)
        self.assertEqual({path.name for path in fixture.iterdir()}, {"tools"})
        self.assertEqual({path.name for path in tools.iterdir()}, {script.name})

    def test_checker_rejects_header_activation_and_body_drift(self):
        skill = self.skill()
        rendered = self.writer.render_rule(skill)
        mutations = {
            "always_apply": rendered.replace("alwaysApply: false", "alwaysApply: true", 1),
            "removed_activation": rendered.replace("alwaysApply: false\n", "", 1),
            "description": rendered.replace("description:", "obsolete_description:", 1),
            "missing_header": rendered.removeprefix("---\n"),
            "bom": "\ufeff" + rendered,
            "historical_body": rendered + "\n历史规则不得回填。\n",
        }
        for case, changed in mutations.items():
            with self.subTest(case=case):
                self.checker.errors.clear()
                self.checker.check_signature_rule(skill, changed, self.destination)
                self.assertTrue(self.checker.errors, f"undetected Rule drift: {case}")

    def test_checker_reports_malformed_authority_without_crashing(self):
        rule = self.writer.render_rule(self.skill())
        for case, skill in self.malformed_sources().items():
            with self.subTest(case=case):
                self.checker.errors.clear()
                self.checker.check_signature_rule(skill, rule, self.destination)
                self.assertTrue(self.checker.errors, f"undetected malformed authority: {case}")


class DshAlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("ios_dsh_checker_tested", CHECKER_PATH)
        cls.checker = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.checker)

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name) / "ios-project"
        self.authority = self.root / ".claude" / "skills"
        for name in ("ios-recon", "ios-unpack"):
            (self.authority / name).mkdir(parents=True)
        self.home = Path(temporary.name) / "home"
        self.home.mkdir()
        for attribute, value in (("ROOT", self.root), ("AUTHORITY", self.authority)):
            patcher = mock.patch.object(self.checker, attribute, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.checker.errors.clear()
        self.checker.checks = 0

    def _write(self, relative, value):
        path = self.home / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding="utf-8")

    @unittest.skipUnless(sys.platform == "win32", "requires Windows junctions")
    def test_dsh_skill_root_must_mirror_authority_with_junctions(self):
        self.checker.check_dsh_skills()
        self.assertTrue(any("missing DSH project skill root" in error
                            for error in self.checker.errors), self.checker.errors)
        dsh = self.root / ".dsh" / "skills"
        dsh.mkdir(parents=True)
        (dsh / "ios-recon").mkdir()
        self.checker.errors.clear()
        self.checker.check_dsh_skills()
        self.assertTrue(any("must mirror authority skill dirs" in error
                            for error in self.checker.errors), self.checker.errors)
        (dsh / "ios-unpack").mkdir()
        self.checker.errors.clear()
        self.checker.check_dsh_skills()
        self.assertTrue(any("not a Windows junction" in error
                            for error in self.checker.errors), self.checker.errors)
        shutil.rmtree(dsh)
        dsh.mkdir(parents=True)
        for name in ("ios-recon", "ios-unpack"):
            result = subprocess.run(
                ["cmd", "/c", "mklink", "/J", str(dsh / name), str(self.authority / name)],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                creationflags=subprocess.CREATE_NO_WINDOW,
            )
            self.assertEqual(result.returncode, 0, result.stdout)
        self.checker.errors.clear()
        self.checker.check_dsh_skills()
        self.assertEqual(self.checker.errors, [])

    def test_claude_project_entry_must_enable_root_servers(self):
        key = str(self.root).replace("\\", "/")
        self._write(".claude.json", {"projects": {key: {
            "enabledMcpjsonServers": ["ios-device", "frida-mcp"],
            "disabledMcpjsonServers": [],
        }}})
        root_servers = {"ios-device": {}, "frida-mcp": {}}
        self.checker.check_claude_project_entry(root_servers, home=self.home)
        self.assertEqual(self.checker.errors, [])
        self._write(".claude.json", {"projects": {key: {
            "enabledMcpjsonServers": ["ios-device"],
            "disabledMcpjsonServers": ["frida-mcp"],
        }}})
        self.checker.errors.clear()
        self.checker.check_claude_project_entry(root_servers, home=self.home)
        self.assertTrue(any("enable every root" in error for error in self.checker.errors),
                        self.checker.errors)
        self.assertTrue(any("must not disable" in error for error in self.checker.errors),
                        self.checker.errors)
        self._write(".claude.json", {"projects": {
            key: {"enabledMcpjsonServers": ["ios-device", "frida-mcp"]},
            key.upper(): {"enabledMcpjsonServers": ["ios-device", "frida-mcp"]},
        }})
        self.checker.errors.clear()
        self.checker.check_claude_project_entry(root_servers, home=self.home)
        self.assertTrue(any("must be unique" in error for error in self.checker.errors),
                        self.checker.errors)

    def _write_profile_package(self, link, bundles=True):
        profile = self.home / ".dsh" / "profiles" / "desktop"
        profile.mkdir(parents=True, exist_ok=True)
        (profile / "package.json").write_text(json.dumps({
            "dependencies": {"dsh-project-mcp": link},
            "dsh": {"profile": {"bundles": (
                ["@deepseek-ai/dsh-base", "dsh-project-mcp"] if bundles
                else ["@deepseek-ai/dsh-base"])}},
        }), encoding="utf-8")
        return profile

    @unittest.skipUnless(sys.platform == "win32", "requires Windows junctions")
    def test_dsh_project_mcp_requires_link_bundle_and_no_global_rows(self):
        plugin = self.home / "plugin-src"
        plugin.mkdir(parents=True)
        plugin_patch = plugin / "cordis.patch.yml"
        plugin_patch.write_text("- insert:\n    - id: project-mcp\n", encoding="utf-8")
        profile = self._write_profile_package("link:" + str(plugin), bundles=True)
        patch = profile / "cordis.patch.yml"
        patch.write_text("- id: ui-chat\n", encoding="utf-8")
        node_modules = profile / "node_modules"
        node_modules.mkdir(parents=True)
        link_path = node_modules / "dsh-project-mcp"
        result = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(link_path), str(plugin)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.checker.check_dsh_project_mcp(home=self.home)
        self.assertEqual(self.checker.errors, [])

        patch.write_text("- id: mcp-x\n  name: \"@deepseek-ai/dsh-mcp-client\"\n",
                         encoding="utf-8")
        self.checker.errors.clear()
        self.checker.check_dsh_project_mcp(home=self.home)
        self.assertTrue(any("must not define global dsh-mcp-client" in error
                            for error in self.checker.errors), self.checker.errors)

        patch.write_text("- id: ui-chat\n", encoding="utf-8")
        self._write_profile_package("link:" + str(plugin), bundles=False)
        self.checker.errors.clear()
        self.checker.check_dsh_project_mcp(home=self.home)
        self.assertTrue(any("bundles must include dsh-project-mcp" in error
                            for error in self.checker.errors), self.checker.errors)

        self._write_profile_package("link:" + str(plugin), bundles=True)
        plugin_patch.rename(plugin / "cordis.patch.yml.off")
        self.checker.errors.clear()
        self.checker.check_dsh_project_mcp(home=self.home)
        self.assertTrue(any("has no bundle patch" in error for error in self.checker.errors),
                        self.checker.errors)
        (plugin / "cordis.patch.yml.off").rename(plugin_patch)

        result = subprocess.run(
            ["cmd", "/c", "rmdir", str(link_path)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.assertEqual(result.returncode, 0, result.stdout)
        self.checker.errors.clear()
        self.checker.check_dsh_project_mcp(home=self.home)
        self.assertTrue(any("node_modules must link dsh-project-mcp" in error
                            for error in self.checker.errors), self.checker.errors)

        self._write_profile_package("0.1.0", bundles=True)
        self.checker.errors.clear()
        self.checker.check_dsh_project_mcp(home=self.home)
        self.assertTrue(any("local link: dependency" in error
                            for error in self.checker.errors), self.checker.errors)


if __name__ == "__main__":
    unittest.main()
