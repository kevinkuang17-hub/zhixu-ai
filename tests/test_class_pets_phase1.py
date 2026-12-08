# -*- coding: utf-8 -*-
import pathlib
import unittest

import lqpet


ROOT = pathlib.Path(__file__).resolve().parent.parent


class ClassPetsPhase1Tests(unittest.TestCase):
    def test_template_has_phase1_layout_and_zero_native_prompts(self):
        html = (ROOT / "templates" / "zhixu" / "class_pets.html").read_text(encoding="utf-8")
        self.assertNotIn("prompt(", html)
        for token in (
            "切换班级",
            "常规模式",
            "课堂极速评价",
            "班务大屏",
            "学生花名册",
            "一键随机选宠",
            "缩小卡片",
            "放大卡片",
            "隐藏宠物形象",
            "批量操作",
            "经验值榜",
            "进步榜",
            "导出明细 CSV",
            'download data-no-loading="1"',
            "modalPetPick",
            "modalRoster",
            "modalEval",
            "modalShopItem",
            "modalRedeem",
        ):
            self.assertIn(token, html)

    def test_backend_supports_26_art_species_and_phase1_actions(self):
        source = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        start = source.index("def zhixu_class_pets():")
        end = source.index("def zhixu_downloads():", start)
        block = source[start:end]
        for token in (
            "if current_user.role == 'student':",
            "abort(403)",
            "if act == 'student_edit':",
            "if act == 'student_transfer':",
            "if act == 'student_random_pets':",
            "elif export_kind == 'ranking':",
            "rank_range = request.args.get('rank_range')",
            "rank_mode = request.args.get('rank_mode')",
            "_lqpet.ART_SPECIES",
            "/static/pets/%s/lv%d.webp",
        ):
            self.assertIn(token, block)
        self.assertEqual(len(lqpet.ART_SPECIES), 26)
        for sp in lqpet.ART_SPECIES:
            self.assertTrue((ROOT / "static" / "pets" / sp / "lv1.webp").exists(), f"missing {sp}/lv1.webp")
            self.assertTrue((ROOT / "static" / "pets" / sp / "lv8.webp").exists(), f"missing {sp}/lv8.webp")


if __name__ == "__main__":
    unittest.main()
