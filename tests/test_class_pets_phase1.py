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

    def test_phase2_models_actions_and_71_cadre_roles(self):
        models_src = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        for cls_name in (
            "class ZhixuClassGroup(db.Model):",
            "class ZhixuClassRule(db.Model):",
            "class ZhixuClassCadre(db.Model):",
            "class ZhixuClassSeatPlan(db.Model):",
        ):
            self.assertIn(cls_name, models_src)

        app_src = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        start = app_src.index("def zhixu_class_pets():")
        end = app_src.index("def zhixu_downloads():", start)
        block = app_src[start:end]
        for token in (
            "if act == 'group_save':",
            "if act == 'group_delete':",
            "if act == 'group_points_adjust':",
            "if act == 'seat_save':",
            "if act == 'seat_auto_fill':",
            "if act == 'cadre_assign':",
            "if act == 'rule_save':",
            "if act == 'rule_delete':",
            "'常规班委'",
            "'检查记录'",
            "'学习岗位'",
            "'秩序安全'",
            "'教室管理'",
            "'卫生劳动'",
            "'物品与环境'",
            "'校本课程课代表'",
            "'营养餐管理员'",
        ):
            self.assertIn(token, block)

        html = (ROOT / "templates" / "zhixu" / "class_pets.html").read_text(encoding="utf-8")
        for token in (
            "规则设置",
            "全部岗位 71",
            "modalRules",
            "modalGroup",
            "modalSeatPick",
            "modalCadre",
            "modalCert",
            "打印 / 保存聘书",
            "一键排座",
            "随机排座",
        ):
            self.assertIn(token, html)

    def test_phase3_toolkit_and_bigscreen_6_themes(self):
        models_src = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        self.assertIn("class ZhixuClassBoardConfig(db.Model):", models_src)

        app_src = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        start = app_src.index("def zhixu_class_pets():")
        end = app_src.index("def zhixu_downloads():", start)
        block = app_src[start:end]
        for token in (
            "if act == 'board_save':",
            "if act == 'class_all_points':",
            "('indigo', 'ocean', 'forest', 'plum', 'warm', 'slate')",
            "board_config=board_config",
        ):
            self.assertIn(token, block)

        html = (ROOT / "templates" / "zhixu" / "class_pets.html").read_text(encoding="utf-8")
        for token in (
            "课堂互动工具",
            "宠物PK",
            "随机点名",
            "课堂倒计时",
            "抽奖扭蛋机",
            "早读大挑战",
            "自习静音挑战",
            "班务大屏",
            "监考大屏",
            "班务设置",
            "今日课表",
            "今日作业",
            "今日值日",
            "今日榜样",
            "班级喊话",
            "全员评分",
            "modalToolkit",
            "modalBoardSettings",
            "modalBsZoom",
        ):
            self.assertIn(token, html)

    def test_phase4_polls_cycle_rewards_and_poster_export(self):
        models_src = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        self.assertIn("class ZhixuClassPoll(db.Model):", models_src)
        self.assertIn("class ZhixuClassCycleReward(db.Model):", models_src)

        app_src = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        start = app_src.index("def zhixu_class_pets():")
        end = app_src.index("def zhixu_downloads():", start)
        block = app_src[start:end]
        for token in (
            "if act == 'poll_create':",
            "if act == 'poll_vote':",
            "if act == 'poll_toggle':",
            "if act == 'poll_delete':",
            "if act == 'cycle_reward_settle':",
            "class_polls=class_polls",
            "cycle_rewards=cycle_rewards",
        ):
            self.assertIn(token, block)

        html = (ROOT / "templates" / "zhixu" / "class_pets.html").read_text(encoding="utf-8")
        for token in (
            "班级投票",
            "发起新投票",
            "modalPollAdd",
            "周期奖励结算",
            "一键结算发放",
            "保存本班成长海报",
            "cpgDownloadPoster",
        ):
            self.assertIn(token, html)

    def test_ai_pet_studio_holiday_and_trending_presets(self):
        models_src = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        self.assertIn("class ZhixuCustomPet(db.Model):", models_src)

        app_src = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        start = app_src.index("def zhixu_class_pets():")
        end = app_src.index("def zhixu_downloads():", start)
        block = app_src[start:end]
        for token in (
            "if act == 'ai_pet_generate':",
            "if act == 'ai_pet_status':",
            "if act == 'ai_pet_delete':",
            "_SEASONAL_HOLIDAYS",
            "佛系卡皮巴拉",
            "ai_pet_presets=ai_pet_presets",
        ):
            self.assertIn(token, block)

        html = (ROOT / "templates" / "zhixu" / "class_pets.html").read_text(encoding="utf-8")
        for token in (
            "modalAiPetStudio",
            "AI 宠物工坊",
            "当季节假日自动推荐",
            "当前流行萌宠预设",
            "立即 AI 生成",
            "cpgSubmitAiPet",
        ):
            self.assertIn(token, html)


if __name__ == "__main__":
    unittest.main()
