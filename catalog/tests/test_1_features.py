"""문제 1 상품 목록 — 지킬 기능 회귀 테스트.

맞다고 볼 값은 docs/rules-1.md(R1~R7)로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
데이터는 notes/keep-1.md 「정답 데이터셋」대로 작게 만든다. 화면에 보이는 글자(read_rows)로 확인한다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


def list_rows(client, url="/products/"):
    return read_rows(client.get(url).content)


class FeatureTests(TestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_only_active_products_are_listed(self):
        cake = make_category("케이크", "cake", display_order=1)
        for i in range(1, 6):
            make_product(f"판매 중 {i}", cake)
        make_product("판매 중지 상품", cake, is_active=False)
        for url in ["/products/", "/products/?category=cake"]:
            with self.subTest(url=url):
                rows = list_rows(self.client, url)
                self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → {len(rows)}줄(5줄이어야 함)")
                self.assertNotIn("판매 중지 상품", names(rows))

    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name_order(self):
        # 일부러 종류 순서 · 이름순과 다르게 등록한다(식빵을 먼저, 이름도 뒤죽박죽)
        bread = make_category("식빵", "bread", display_order=2)
        cake = make_category("케이크", "cake", display_order=1)
        make_product("우유 식빵", bread)
        make_product("호두 롤", cake)
        make_product("가장 빠른 식빵", bread)  # 이름만 보면 맨 앞이지만 식빵(2)이라 케이크 뒤
        make_product("녹차 롤", cake)
        self.assertEqual(
            names(list_rows(self.client)),
            ["녹차 롤", "호두 롤", "가장 빠른 식빵", "우유 식빵"],
        )

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_three_then_rest(self):
        cake = make_category("케이크", "cake")
        make_product("재료 3개", cake, ingredients=["호두", "밀가루", "버터"])  # 이름순과 다르게 넣는다
        make_product("재료 4개", cake, ingredients=["호두", "밀가루", "버터", "설탕"])
        make_product("재료 5개", cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["재료 3개"]["ingredients"], "밀가루, 버터, 호두")
        self.assertEqual(rows["재료 4개"]["ingredients"], "밀가루, 버터, 설탕 외 1개")
        self.assertEqual(rows["재료 5개"]["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_stock_sums_open_stores_only(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        suwon = make_store("수원점", is_open=False)
        make_product("영업 둘 + 휴업", cake, stocks=[(main, 3), (gangnam, 4), (suwon, 10)])
        make_product("휴업에만 재고", cake, stocks=[(suwon, 5)])
        make_product("영업 0 + 휴업 5", cake, stocks=[(main, 0), (suwon, 5)])
        make_product("영업 1개", cake, stocks=[(gangnam, 1)])
        make_product("재고 행 없음", cake)
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["영업 둘 + 휴업"]["stock"], "7개")
        self.assertEqual(rows["휴업에만 재고"]["stock"], "품절")
        self.assertEqual(rows["영업 0 + 휴업 5"]["stock"], "품절")
        self.assertEqual(rows["영업 1개"]["stock"], "1개")
        self.assertEqual(rows["재고 행 없음"]["stock"], "품절")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rating_excludes_hidden_and_rounds_half_up(self):
        cake = make_category("케이크", "cake")
        make_product("4.25점", cake, reviews=[4, 4, 5, 4, (1, True)])  # (4+4+5+4)/4 = 4.25 → 4.3
        make_product("리뷰 없음", cake)
        make_product("5점 하나", cake, reviews=[5])
        make_product("숨김만", cake, reviews=[(1, True), (2, True)])
        make_product("4.2점", cake, reviews=[4, 4, 4, 4, 5])  # 21/5 = 4.2
        rows = by_name(list_rows(self.client))
        self.assertEqual(rows["4.25점"]["rating"], "4.3 (4)")
        self.assertEqual(rows["리뷰 없음"]["rating"], "리뷰 없음")
        self.assertEqual(rows["5점 하나"]["rating"], "5.0 (1)")
        self.assertEqual(rows["숨김만"]["rating"], "리뷰 없음")
        self.assertEqual(rows["4.2점"]["rating"], "4.2 (5)")

    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cake = make_category("케이크", "cake")
        make_product("호두 파운드", cake, slug="cake-001")
        row = by_name(list_rows(self.client))["호두 파운드"]
        self.assertEqual(row["href"], "/products/cake-001/")
        response = self.client.get(row["href"])
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "호두 파운드")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_changes_show_on_next_request(self):
        cake = make_category("케이크", "cake")
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("호두 파운드", cake, stocks=[(main, 3), (gangnam, 4)], reviews=[4, 4])
        other = make_product("다른 상품", cake, stocks=[(main, 1)], reviews=[2])
        first = by_name(list_rows(self.client))
        self.assertEqual(first["호두 파운드"]["stock"], "7개")
        self.assertEqual(first["호두 파운드"]["rating"], "4.0 (2)")

        Stock.objects.filter(product=product, store=main).update(quantity=8)  # 3 → 8
        Review.objects.create(product=product, rating=5)  # 4, 4, 5 → 4.3 (3)
        second = by_name(list_rows(self.client))
        self.assertEqual(second["호두 파운드"]["stock"], "12개", "본점 재고 3 → 8로 바꾼 뒤 새로 고침(8 + 4 = 12개여야 함)")
        self.assertEqual(second["호두 파운드"]["rating"], "4.3 (3)")
        self.assertEqual(second["다른 상품"]["stock"], "1개")  # 다른 상품은 그대로
        self.assertEqual(second["다른 상품"]["rating"], "2.0 (1)")

        Review.objects.filter(product=product, rating=5).update(is_hidden=True)  # 숨기면 다시 4.0 (2)
        self.assertEqual(by_name(list_rows(self.client))["호두 파운드"]["rating"], "4.0 (2)")

    # 상품 상세의 별점도 목록과 같게 보인다
    def test_r8_detail_rating_matches_list(self):
        cake = make_category("케이크", "cake")
        cases = {
            "별점 넷 + 숨김": ([4, 4, 5, 4, (1, True)], "4.3 (4)"),
            "별점 없음": ([], "리뷰 없음"),
            "숨김만": ([(1, True)], "리뷰 없음"),
            "별점 하나": ([5], "5.0 (1)"),
        }
        for name, (reviews, expected) in cases.items():
            make_product(name, cake, reviews=reviews)
        rows = by_name(list_rows(self.client))
        for name, (reviews, expected) in cases.items():
            with self.subTest(product=name):
                html = self.client.get(rows[name]["href"]).content.decode("utf-8")
                detail = " ".join(DETAIL_RATING.search(html).group(1).split())
                self.assertEqual(detail, expected, f"상세 별점 「{detail}」 ≠ 규칙 값 「{expected}」")
                self.assertEqual(rows[name]["rating"], detail, "목록 별점과 상세 별점이 다르다")
