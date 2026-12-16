"""문제 2 회원가 — 재현 테스트 (고치기 전에는 실패가 정상, 고친 뒤 통과).

맞다고 볼 값은 docs/rules-2.md(P2 · P3 · P4)로 계산한 값이다. 지금 장바구니 단가(3,920원)를 정답으로 옮기지 않는다.
할인율 15%는 테스트 안에서만 덮어쓴다(bakery/settings.py는 바꾸지 않는다).
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import describe_follow, follow_report, source_report


class ProblemTests(TestCase):
    def setUp(self):
        self.walnut = make_product("호두 깜빠뉴", make_category("하드빵", "hard-bread"), price=4350, slug="walnut-campagne")

    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_price_equals_detail_member_price(self):
        seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        # 규칙: 4,350 × 90 ÷ 100 = 3,915 → 10원 미만 버림 3,910원, 3,910 × 2 = 7,820원
        self.assertEqual(seen["detail"], "3,910원", "상세 회원가(규칙값)")
        self.assertEqual(seen["cart_unit"], seen["detail"], "장바구니 단가 = 상세 회원가")
        self.assertEqual(seen["cart_unit"], "3,910원")
        self.assertEqual(seen["cart_total"], seen["order_total"], "장바구니 합계 = 주문 금액")
        self.assertEqual(seen["order_total"], "7,820원")

    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_changing_only_the_setting_changes_all_screens(self):
        # 15%: 4,350 × 85 ÷ 100 = 3,697.5 → 10원 미만 버림 3,690원, 배너 「골드 회원 15% 할인」
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            seen = screen_prices(self.client, "walnut-campagne", quantity=2, tier="gold")
        report = follow_report(seen)
        following = sum(ok for ok, _ in report.values())
        self.assertEqual(following, len(report), describe_follow(report))

    # 기능: 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_rate_is_read_from_one_setting_and_not_hardcoded(self):
        found = source_report()
        self.assertEqual(len(found["setting_reads"]), 1, f"설정 참조 1곳이어야 함: {found['setting_reads']}")
        self.assertEqual(found["literals"], [], f"화면 코드에 할인 숫자 · 문구가 없어야 함: {found['literals']}")
