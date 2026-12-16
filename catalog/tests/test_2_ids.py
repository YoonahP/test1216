"""문제 2 — 기능 · 테스트 ID 검사. 공통 로직은 catalog/tests/ids.py.

잡는 것: ID 형식 · 중복 · 매핑(notes/FEATURE_MAP.md)과 문제 2 테스트 주석이 어긋나는 곳.
테스트 칸이 빈 행(테스트를 만들기 전인 기능)은 건너뛴다.
"""

from django.test import SimpleTestCase

from catalog.tests import ids

PROBLEM = 2


class IdTests(SimpleTestCase):
    def assert_no_errors(self, errors):
        self.assertEqual(errors, [], "\n" + "\n".join(errors))

    def test_ids_have_valid_format(self):
        self.assert_no_errors(ids.check_format(ids.read_map_rows()))

    def test_ids_are_unique(self):
        self.assert_no_errors(ids.check_duplicates(ids.read_map_rows()))

    def test_mapped_tests_exist(self):
        self.assert_no_errors(ids.check_mapped_tests_exist(ids.read_map_rows()))

    def test_map_and_test_comments_agree(self):
        self.assert_no_errors(ids.check_comments(ids.read_map_rows(), PROBLEM))

    def test_checklist_ids_agree_with_map(self):
        self.assert_no_errors(ids.check_checklist(ids.read_map_rows(), PROBLEM))
