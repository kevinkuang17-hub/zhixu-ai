import unittest

from teacher_planner import build_lesson_prompt, normalize_lesson_request


class TeacherLessonPlannerTests(unittest.TestCase):
    def test_required_fields_are_validated(self):
        data, error = normalize_lesson_request({"grade": "小学五年级", "subject": "数学"})
        self.assertIsNotNone(data)
        self.assertIn("教学主题", error)

    def test_duration_must_be_within_safe_bounds(self):
        payload = {"grade": "小学五年级", "subject": "科学", "topic": "植物", "duration": "181"}
        data, error = normalize_lesson_request(payload)
        self.assertEqual(data["duration"], 40)
        self.assertIn("10 至 180", error)

    def test_input_lengths_are_bounded_and_controls_removed(self):
        payload = {
            "grade": "五年级" + "年" * 100,
            "subject": "科学",
            "topic": "植物\n生长",
            "duration": "40",
            "class_context": "基础差异较大" + "情" * 1000,
        }
        data, error = normalize_lesson_request(payload)
        self.assertIsNone(error)
        self.assertLessEqual(len(data["grade"]), 80)
        self.assertLessEqual(len(data["class_context"]), 500)
        self.assertIn("\n", data["topic"])

    def test_prompt_requires_observable_objectives_and_exact_timing(self):
        data, error = normalize_lesson_request({
            "grade": "小学五年级",
            "subject": "数学",
            "topic": "分数",
            "duration": "40",
        })
        self.assertIsNone(error)
        prompt = build_lesson_prompt(data)
        self.assertIn("分钟数合计必须等于课时", prompt)
        self.assertIn("可观察、可评估", prompt)
        self.assertIn("不得包含学生姓名或身份信息", prompt)
        self.assertIn("课堂安全", prompt)


if __name__ == "__main__":
    unittest.main()
