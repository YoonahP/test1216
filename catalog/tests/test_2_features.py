"""문제 2 회원가 — 지킬 기능 회귀 테스트.

맞다고 볼 값은 docs/rules-2.md(P1~P4)로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
데이터는 notes/keep-2.md 「정답 데이터셋」대로 작게 만든다. 화면에 보이는 글자와 저장된 주문 금액으로 확인한다.

장바구니 단가는 정가 4,350원일 때 지금 규칙값(3,910원)과 달라(알려진 버그, 재현 테스트 C1) 이 파일에서는
정가 4,350원의 장바구니 단가를 확인하지 않는다. 장바구니는 끝자리 처리에서 갈리지 않는 5,000원 · 2,990원으로 확인한다.
"""

import re

from django.test import TestCase

from catalog.models import Order
from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices, set_tier

BANNER = re.compile(r'id="member-banner"[^>]*>(.*?)</', re.S)


def element_text(html, element_id):
    m = re.search(rf'id="{element_id}"[^>]*>(.*?)</', html, flags=re.S)
    return " ".join(re.sub(r"<[^>]+>", "", m.group(1)).split()) if m else ""


def banner_text(client, url):
    m = BANNER.search(client.get(url).content.decode("utf-8"))
    return " ".join(re.sub(r"<[^>]+>", "", m.group(1)).split()) if m else ""


def checkout(client, tier, items):
    """등급을 고르고 (상품, 수량)들을 담아 장바구니 합계와 주문 완료 합계, 저장된 주문 금액을 돌려준다."""
    set_tier(client, tier)
    client.post("/cart/clear/")
    for product, quantity in items:
        client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
    cart = client.get("/cart/").content.decode("utf-8")
    order_page = client.post("/order/", follow=True).content.decode("utf-8")
    return element_text(cart, "cart-total"), element_text(order_page, "order-total"), Order.objects.order_by("-id").first().total


class FeatureTests(TestCase):
    def setUp(self):
        self.bread = make_category("하드빵", "hard-bread")

    def product(self, price, name="상품"):
        return make_product(f"{name} {price}", self.bread, price=price)

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_tier_sees_list_price_on_every_screen(self):
        walnut = self.product(4350, "호두 깜빠뉴")
        # 일반 등급: 목록 · 상세 · 장바구니 · 주문 완료 모두 정가 4,350원
        basic = screen_prices(self.client, walnut.slug, quantity=1, tier="basic")
        for screen in ("list", "detail", "cart_unit", "cart_line", "cart_total", "order_unit", "order_total"):
            with self.subTest(screen=screen):
                self.assertEqual(basic[screen], "4,350원", f"일반 등급 {screen}: 정가 4,350원이어야 함")
        # 경계의 반대쪽: 같은 상품을 골드로 보면 4,350 × 90 ÷ 100 = 3,915 → 3,910원
        gold = screen_prices(self.client, walnut.slug, quantity=1, tier="gold")
        self.assertEqual(gold["list"], "3,910원")
        self.assertEqual(gold["detail"], "3,910원")
        self.assertEqual(gold["order_unit"], "3,910원")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-002
    def test_p1_basic_tier_three_items_and_no_banner(self):
        item = self.product(2995, "정가 2995")
        seen = screen_prices(self.client, item.slug, quantity=3, tier="basic")
        self.assertEqual(seen["cart_unit"], "2,995원")
        self.assertEqual(seen["cart_line"], "8,985원", "2,995 × 3 = 8,985")
        self.assertEqual(seen["cart_total"], "8,985원")
        self.assertEqual(seen["order_unit"], "2,995원")
        self.assertEqual(seen["order_total"], "8,985원")
        self.assertEqual(seen["banner"], "", "일반 등급에는 배너가 없다(규칙에는 없지만 지금 화면의 동작)")
        self.assertEqual(Order.objects.order_by("-id").first().total, 8985, "저장된 주문 금액도 정가 기준")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_ten_won(self):
        # 정가 → 규칙값: 4,350 → 3,915 → 3,910 / 5,000 → 4,500 / 2,990 → 2,691 → 2,690
        cases = [(4350, "3,910원", 3910), (5000, "4,500원", 4500), (2990, "2,690원", 2690)]
        for price, expected, stored in cases:
            with self.subTest(price=price):
                item = self.product(price, f"정가{price}")
                seen = screen_prices(self.client, item.slug, quantity=1, tier="gold")
                self.assertEqual(seen["list"], expected, f"목록 회원가: {price}원 → {expected}")
                self.assertEqual(seen["detail"], expected, f"상세 회원가: {price}원 → {expected}")
                self.assertEqual(seen["order_unit"], expected, f"주문 완료 단가: {price}원 → {expected}")
                self.assertEqual(Order.objects.order_by("-id").first().total, stored, f"저장된 주문 금액: {price}원 1개")

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-002
    def test_p2_gold_cart_unit_for_prices_without_rounding_difference(self):
        # 장바구니 단가: 5,000 → 4,500 / 2,990 → 2,690 (4,350원은 알려진 버그라 재현 테스트 C1이 맡는다)
        for price, expected in [(5000, "4,500원"), (2990, "2,690원")]:
            with self.subTest(price=price):
                item = self.product(price, f"정가{price}")
                seen = screen_prices(self.client, item.slug, quantity=1, tier="gold")
                self.assertEqual(seen["cart_unit"], expected)

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_total_is_unit_price_times_quantity(self):
        walnut = self.product(4350, "호두 깜빠뉴")
        seen = screen_prices(self.client, walnut.slug, quantity=2, tier="gold")
        self.assertEqual(seen["order_unit"], "3,910원")
        self.assertEqual(seen["order_total"], "7,820원", "3,910 × 2 = 7,820")
        self.assertEqual(Order.objects.order_by("-id").first().total, 7820)
        # 장바구니 줄 금액(5,000원 → 4,500원): 4,500 × 3 = 13,500
        five = self.product(5000)
        seen = screen_prices(self.client, five.slug, quantity=3, tier="gold")
        self.assertEqual(seen["cart_unit"], "4,500원")
        self.assertEqual(seen["cart_line"], "13,500원", "4,500 × 3 = 13,500")
        self.assertEqual(seen["cart_total"], "13,500원")
        self.assertEqual(seen["order_total"], "13,500원")

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-002
    def test_p3_total_adds_every_line(self):
        walnut, five, cheap = self.product(4350, "호두 깜빠뉴"), self.product(5000), self.product(2990)
        # 주문: 3,910 × 2 + 4,500 × 1 = 12,320 (장바구니는 4,350원 단가가 아직 다르므로 주문 쪽만 본다)
        _, order_total, stored = checkout(self.client, "gold", [(walnut, 2), (five, 1)])
        self.assertEqual(order_total, "12,320원")
        self.assertEqual(stored, 12320, "저장된 주문 금액")
        # 장바구니: 4,500 × 1 + 2,690 × 2 = 9,880
        cart_total, order_total, stored = checkout(self.client, "gold", [(five, 1), (cheap, 2)])
        self.assertEqual(cart_total, "9,880원")
        self.assertEqual(order_total, "9,880원")
        self.assertEqual(stored, 9880)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_rate_matches_applied_rate(self):
        five = self.product(5000)
        set_tier(self.client, "gold")
        for url in ["/", "/products/", f"/products/{five.slug}/", "/cart/"]:
            with self.subTest(url=url):
                self.assertEqual(banner_text(self.client, url), "골드 회원 10% 할인")
        # 주문 완료 화면의 배너
        self.client.post(f"/cart/add/{five.slug}/", {"quantity": 1})
        order_page = self.client.post("/order/", follow=True).content.decode("utf-8")
        self.assertEqual(element_text(order_page, "member-banner"), "골드 회원 10% 할인")
        # 실제 적용 할인율 = (5,000 − 회원가) ÷ 5,000 × 100 = 10 → 배너의 숫자와 같다
        seen = screen_prices(self.client, five.slug, quantity=1, tier="gold")
        price = int(seen["detail"].replace(",", "").replace("원", ""))
        applied = (5000 - price) * 100 // 5000
        self.assertEqual(applied, 10)
        self.assertIn(f"{applied}%", seen["banner"])

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-002
    def test_p4_basic_tier_has_no_banner(self):
        set_tier(self.client, "basic")
        for url in ["/", "/products/", "/cart/"]:
            with self.subTest(url=url):
                self.assertEqual(banner_text(self.client, url), "", "일반 등급에는 배너가 없다(규칙에는 없지만 지금 화면의 동작)")
