# FEATURE_MAP — 기능 · 코드 · 테스트 매핑

파일을 고쳤을 때 그 영향 범위의 테스트만 먼저 골라 돌리기 위한 표다. 선별 규칙 · 유지 규칙은 `CLAUDE.md` 「공통 규칙」, ID 형식은 「이름 규칙」의 「ID 규칙」을 따른다.

- 이 파일은 문제 담당 서브에이전트가 직접 쓰지 않는다. 담당의 보고를 받아 메인 대화가 한 번에 적는다.
- 문제 1 · 2 · 3 기능 모두 테스트 칸까지 채웠다(문제 2 · 3은 3단계 기능 중심 테스트 보고에서 옮겼다).
- 테스트 칸은 `테스트 ID → 테스트 이름`이다. 여럿이면 `<br>`로 나눈다. 테스트를 만들기 전인 기능은 칸을 비운다(ID 검사 테스트가 건너뛴다).
- 검증 기준 번호는 `harness/CONTRACT-N.md`의 번호다(문제 1은 R · G, 문제 2는 P · C · G, 문제 3은 OK · RP · PRIO · C · ST).
- 한 행은 한 줄로 쓴다(검사 테스트가 줄 단위로 읽는다).

## 기능 ↔ 코드 ↔ 테스트

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | catalog/views.py:product_list | T-CATALOG-001-FUNC-001 → test_r1_only_active_products_are_listed | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | catalog/views.py:product_list | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name_order | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | catalog/models.py:Product.ingredient_names · catalog/views.py:product_list | T-CATALOG-003-FUNC-001 → test_r3_ingredients_sorted_three_then_rest | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | catalog/models.py:Product.stock_total · catalog/views.py:product_list | T-CATALOG-004-FUNC-001 → test_r4_stock_sums_open_stores_only | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | catalog/models.py:Product.rating_summary · catalog/views.py:product_list | T-CATALOG-005-FUNC-001 → test_r5_rating_excludes_hidden_and_rounds_half_up | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | templates/catalog/product_list.html · catalog/urls.py · catalog/shop_views.py:product_detail | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | catalog/views.py:product_list · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-007-FUNC-001 → test_r7_changes_show_on_next_request | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | catalog/models.py:Product.rating_summary · catalog/shop_views.py:product_detail · templates/catalog/product_detail.html | T-CATALOG-008-FUNC-001 → test_r8_detail_rating_matches_list | R8 |
| F-CATALOG-009 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | catalog/views.py:product_list · catalog/models.py:Product.ingredient_names · catalog/models.py:Product.stock_total · catalog/models.py:Product.rating_summary | T-CATALOG-009-REG-001 → test_g1_query_count_does_not_grow_with_products | G1 |
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-001-FUNC-001 → test_p1_basic_tier_sees_list_price_on_every_screen<br>T-PRICING-001-FUNC-002 → test_p1_basic_tier_three_items_and_no_banner | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py:product_detail · catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_to_ten_won<br>T-PRICING-002-FUNC-002 → test_p2_gold_cart_unit_for_prices_without_rounding_difference | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:order_create · templates/catalog/cart.html · templates/catalog/order_complete.html | T-PRICING-003-FUNC-001 → test_p3_line_total_is_unit_price_times_quantity<br>T-PRICING-003-FUNC-002 → test_p3_total_adds_every_line | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | templates/partials/header_extra.html (공용) | T-PRICING-004-FUNC-001 → test_p4_banner_rate_matches_applied_rate<br>T-PRICING-004-FUNC-002 → test_p4_basic_tier_has_no_banner | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | catalog/shop_views.py:cart_view · catalog/shop_views.py:product_detail | T-PRICING-005-REG-001 → test_c1_cart_unit_price_equals_detail_member_price | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py · templates/partials/header_extra.html (공용) | T-PRICING-006-REG-001 → test_g1_changing_only_the_setting_changes_all_screens | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고, 화면 코드에 숫자를 적지 않는다 | catalog/templatetags/member.py:member_price · catalog/shop_views.py · templates/partials/header_extra.html (공용) | T-PRICING-007-REG-001 → test_g2_rate_is_read_from_one_setting_and_not_hardcoded | G2 |
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | reservations/views.py:reservation_new (저장과 알림 78~84줄) | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saves_one_reservation_and_one_notification | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | reservations/views.py:reservation_new (58~59줄) | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_inside_hours_until_30_minutes_before_closing | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | reservations/views.py:reservation_new (60~61줄) | T-PICKUP-003-FUNC-001 → test_rp3_pickup_from_two_hours_ahead | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | reservations/views.py:reservation_new (49~50줄) | T-PICKUP-004-FUNC-001 → test_rp4_pickup_date_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | reservations/views.py:reservation_new (47~48줄) | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내한다 | reservations/views.py:reservation_new (63~70줄) | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_daily_limit_shows_remaining_quantity<br>T-PICKUP-006-FUNC-002 → test_rp6_default_limit_is_20_without_capacity_row_and_products_are_separate | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어겨도 안내는 우선순위가 가장 높은 하나만 보인다 | reservations/views.py:reservation_new (47~70줄의 if 연쇄 순서) | T-PICKUP-007-FUNC-001 → test_prio_only_highest_priority_message_is_shown | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | reservations/views.py:reservation_new (51~52줄) | T-PICKUP-008-REG-001 → test_c1_closed_monday_is_rejected_and_nothing_is_saved<br>T-PICKUP-008-REG-002 → test_c1_open_sunday_is_accepted<br>T-PICKUP-008-REG-003 → test_c1_closed_day_message_comes_before_business_hours_message<br>T-PICKUP-008-REG-004 → test_c1_closed_weekday_follows_the_store_setting | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | reservations/views.py:reservation_new (66줄) | T-PICKUP-009-REG-001 → test_c2_over_limit_at_a_different_time_is_rejected<br>T-PICKUP-009-REG-002 → test_c2_exactly_filling_the_limit_at_a_different_time_is_accepted<br>T-PICKUP-009-REG-003 → test_c2_reservation_on_another_day_is_not_counted<br>T-PICKUP-009-REG-004 → test_c2_each_accepted_reservation_counts_for_the_next_one<br>T-PICKUP-009-REG-005 → test_c2_early_morning_reservation_counts_on_the_same_seoul_day<br>T-PICKUP-009-REG-006 → test_c2_next_day_early_morning_reservation_is_not_counted | C2 |
| F-PICKUP-010 | 예약 접수 화면 아래 「예약 현황」 표가 날짜 · 매장 · 상품별 합계와 한도 초과를 보여 준다 | reservations/status.py:daily_status | T-PICKUP-010-FUNC-001 → test_st_status_table_shows_totals_and_over_limit | ST |

문제 2 · 3 행의 상태:
- `notes/keep-2.md` · `notes/keep-3.md`에 붙은 ID가 확정된 ID다(F-PRICING-001~004 · F-PICKUP-001~007 · F-PICKUP-010). F-PRICING-005~007 · F-PICKUP-008 · 009는 재현 테스트가 맡는 기능이라 체크리스트에 적지 않는다.
- F-PICKUP-006(같은 시각의 한도)과 F-PICKUP-009(시각이 달라도 그날 합계)는 같은 규칙 RP6의 두 면이다. 지금은 같은 시각이 맞고 다른 시각이 틀려서 테스트가 달라 합치지 않았다.
- F-PICKUP-010의 검증 기준 번호 ST는 3단계에서 새로 붙였다.

## 공용 코드 — 모든 화면이 실행한다

여기 있는 파일이 바뀌면 어느 기능 하나로 좁히지 않고 테스트를 전부 돌린다.

| 코드(파일:함수) | 표시 | 이유 |
|---|---|---|
| templates/base.html | 공용 | 모든 화면 템플릿이 `extends`한다 |
| templates/partials/header_extra.html · templates/partials/nav_extra.html | 공용 | `base.html`이 모든 화면에 include한다 |
| catalog/context_processors.py:member | 공용 | 모든 템플릿을 그릴 때 실행한다(`bakery/settings.py`에 등록) |
| bakery/settings.py · bakery/urls.py | 공용 | 설정과 주소 연결은 모든 요청이 지난다 |
| catalog/models.py의 필드 · 관계 · Meta(함수 아래 줄 말고 모델 정의) · catalog/migrations/ | 공용 | 모델 정의는 모든 화면의 쿼리에 영향을 준다 |
