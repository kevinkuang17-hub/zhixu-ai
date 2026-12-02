import json
import unittest

from teacher_question_generator import (
    build_question_prompt,
    normalize_question_request,
    parse_question_response,
)


class TeacherQuestionGeneratorTests(unittest.TestCase):
    def test_required_fields_are_validated(self):
        data, error = normalize_question_request({"grade": "小学五年级", "subject": "数学"})
        self.assertIsNotNone(data)
        self.assertIn("知识点", error)

    def test_count_and_difficulty_are_bounded(self):
        base = {"grade": "五年级", "subject": "数学", "topic": "分数"}
        data, error = normalize_question_request(dict(base, count="21"))
        self.assertEqual(data["count"], 5)
        self.assertIn("1 至 20", error)
        data, error = normalize_question_request(dict(base, difficulty="专家级"))
        self.assertIn("有效的难度", error)

    def test_input_lengths_and_control_characters(self):
        data, error = normalize_question_request({
            "grade": "五年级" + "年" * 100,
            "subject": "数学",
            "topic": "分数\n加减法",
            "count": "3",
            "requirements": "要求" + "细" * 1200,
        })
        self.assertIsNone(error)
        self.assertLessEqual(len(data["grade"]), 80)
        self.assertLessEqual(len(data["requirements"]), 1000)
        self.assertIn("\n", data["topic"])

    def test_prompt_includes_exact_count_and_json_contract(self):
        data, error = normalize_question_request({
            "grade": "小学五年级", "subject": "数学", "topic": "分数",
            "question_type": "single_choice", "count": "3",
        })
        self.assertIsNone(error)
        prompt = build_question_prompt(data)
        self.assertIn("必须恰好生成 3 道题", prompt)
        self.assertIn('"questions"', prompt)
        self.assertIn("4 个选项", prompt)

    def test_choice_answers_must_match_four_unique_options(self):
        data, error = normalize_question_request({
            "grade": "五年级", "subject": "数学", "topic": "分数", "count": "1",
        })
        self.assertIsNone(error)
        payload = {"questions": [{
            "stem": "1/2 + 1/2 = ?", "options": ["1", "2", "3", "4"],
            "answer": "5", "explanation": "分母相同，分子相加。", "points": 2,
        }]}
        result, error = parse_question_response(json.dumps(payload, ensure_ascii=False), data)
        self.assertIsNone(result)
        self.assertIn("答案与选项不匹配", error)

    def test_valid_question_is_normalized(self):
        data, error = normalize_question_request({
            "grade": "五年级", "subject": "数学", "topic": "分数", "count": "1",
        })
        self.assertIsNone(error)
        payload = {"questions": [{
            "stem": "1/2 + 1/2 = ?", "options": ["1", "2", "3", "4"],
            "answer": "1", "explanation": "分母相同，分子相加。", "points": 2,
        }]}
        result, error = parse_question_response(json.dumps(payload, ensure_ascii=False), data)
        self.assertIsNone(error)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["number"], 1)
        self.assertEqual(result[0]["points"], 2)

    def test_non_choice_questions_do_not_keep_options(self):
        data, error = normalize_question_request({
            "grade": "五年级", "subject": "数学", "topic": "分数",
            "question_type": "short_answer", "count": "1",
        })
        self.assertIsNone(error)
        payload = {"questions": [{
            "stem": "什么是最简分数？", "options": ["无关选项"],
            "answer": "分子分母互质的分数。", "explanation": "最大公因数为 1。",
            "points": 2,
        }]}
        result, error = parse_question_response(json.dumps(payload, ensure_ascii=False), data)
        self.assertIsNone(error)
        self.assertEqual(result[0]["options"], [])

    def test_rejects_wrong_question_count(self):
        data, error = normalize_question_request({
            "grade": "五年级", "subject": "数学", "topic": "分数", "count": "2",
        })
        result, error = parse_question_response('{"questions":[]}', data)
        self.assertIsNone(result)
        self.assertIn("数量不符合", error)


if __name__ == "__main__":
    unittest.main()
