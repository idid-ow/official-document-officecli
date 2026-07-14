from pathlib import Path
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]


class ExamplesAndDemosTests(unittest.TestCase):
    def test_every_doc_type_has_examples_markdown(self) -> None:
        for spec_path in (REPO_ROOT / "prompts" / "doc-types").glob("*/spec.md"):
            examples_path = spec_path.parent / "examples.md"
            self.assertTrue(
                examples_path.exists(),
                f"Missing examples.md for {spec_path.parent.name}",
            )

    def test_online_minutes_demo_uses_wo_de_dao_dun_theme(self) -> None:
        base = REPO_ROOT / "样例" / "online" / "minutes-纪要"
        task = (base / "task.md").read_text(encoding="utf-8")
        materials = (base / "materials.md").read_text(encoding="utf-8")
        readme = (base / "README.md").read_text(encoding="utf-8")

        self.assertIn("我的刀盾", task)
        self.assertIn("我的刀盾", materials)
        self.assertIn("我的刀盾", readme)
        self.assertNotIn("“刀盾”网络传播热度情况", readme)

    def test_representative_officecli_docx_samples_exist(self) -> None:
        expected = {
            "online/notice-通知/20260404-关于开展“我的刀盾”传播素材整理工作的通知-v01.docx",
            "online/request-请示/20260404-关于申请开展“我的刀盾”传播案例梳理工作的请示-v01.docx",
            "online/report-报告/20260404-关于“我的刀盾”网络传播情况的报告-v01.docx",
            "online/minutes-纪要/20260404-关于研究“我的刀盾”网络传播情况的专题会议纪要-v01.docx",
            "offline/special-report-情况专报/20260404-关于“我的刀盾”网络传播情况的专报-v01.docx",
            "offline/work-plan-工作方案/20260404-“我的刀盾”传播素材整理工作方案-v01.docx",
        }

        for rel in expected:
            path = REPO_ROOT / "样例" / rel
            self.assertTrue(path.is_file(), f"Missing OfficeCLI DOCX sample: {rel}")


if __name__ == "__main__":
    unittest.main()
