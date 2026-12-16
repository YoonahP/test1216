"""문제 1 상품 목록 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과)."""

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from catalog.tests.factories import make_products

LIMIT = 8  # 검증 기준 G1: 쿼리 수 상한


def count_queries(client, url="/products/"):
    with CaptureQueriesContext(connection) as captured:
        client.get(url)
    return len(captured.captured_queries)


class ProblemTests(TestCase):
    # 목록을 여는 쿼리 수가 상품 수와 무관하다
    def test_g1_query_count_does_not_grow_with_products(self):
        make_products(5)
        small = count_queries(self.client)
        make_products(20)  # 모두 25개
        large = count_queries(self.client)
        self.assertEqual(
            large,
            small,
            f"상품 5개 → 쿼리 {small}개, 상품 25개 → 쿼리 {large}개({large - small}개 증가, 0이어야 함)",
        )
        self.assertLessEqual(large, LIMIT, f"쿼리 {large}개(상한 {LIMIT}개)")
