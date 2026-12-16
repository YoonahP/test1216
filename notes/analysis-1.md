# 문제 1 원인 분석 — 상품 목록이 점점 느려진다

코드는 고치지 않았다. 근거는 `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」 · 서버 창 `[디버그]` 줄 · 직접 읽은 코드다.

## 1. 코드를 따라간 길

요청 `/products/` → `catalog/urls.py:9` → `catalog.views.product_list`(`catalog/views.py:27`) → `templates/catalog/product_list.html` → `catalog/models.py`의 `Product` 속성.

- 뷰: `Product.objects.filter(is_active=True).order_by(...)`로 상품을 한 번에 가져오지만 `select_related` · `prefetch_related`가 없다(`catalog/views.py:29`). 종류 필터용 `category_nav()`가 1쿼리, `?category=`가 있으면 `get_object_or_404`가 1쿼리다.
- 템플릿: 상품마다 한 줄을 돌며 아래를 부른다(`product_list.html`).

## 2. 왜 느린가 — 계산한 쿼리 수와 측정값

| 줄마다 부르는 것 | 쿼리 | 근거 |
|---|---|---|
| `product.category.name` | 1 | `product_list.html:20` — 종류를 미리 가져오지 않았다 |
| `product.ingredient_names` | 1 | `product_list.html:23` → `catalog/models.py:54` `self.ingredients.order_by("name")` |
| `product.stock_total` | 1 | `product_list.html:24` → `catalog/models.py:62` `self.stocks.filter(...).aggregate(...)` |
| `product.rating_summary` | 2 | `product_list.html:27`에서 두 번 부른다(`if`와 `{{ }}`) → `catalog/models.py:68` `aggregate`가 매번 쿼리 |

계산: 쿼리 = 상품 수 × 5 + 3(상품 목록 1 + `category_nav` 1 + 종류 선택 시 `get_object_or_404` 1; 전체 목록은 종류 선택이 없어 +2).

| 화면 | 상품 수 | 계산 | 측정 | 맞나 |
|---|---|---|---|---|
| `?category=cake` | 20 | 20×5+3 = 103 | 103 | 맞다 |
| `?category=bread` | 120 | 120×5+3 = 603 | 603 | 맞다 |
| `/products/` | 600 | 600×5+2 = 3,002 | 3,002 | 맞다 |

측정은 `harness/results/1/measure-repro.json`(`measure.py 1 --label repro`). 계산과 측정이 세 화면 모두 같아서 이 원인(상품마다 속성이 DB를 다시 침)으로 본다. 시간은 참고값이다(전체 8,148.2ms 중앙값, 개별값 흔들림 큼).

## 3. 어떻게 고칠까 — 두 방법 비교

제약: 페이지 나누기 금지(제약 1) · 결과 저장 재사용 금지(제약 2, R7). 그래서 한 요청 안에서 쿼리 수를 줄이는 방법만 쓴다.

| | 방법 A: 뷰에서 계산해 템플릿에 넘김 | 방법 B: 뷰가 미리 가져오고 모델 속성이 그 값을 쓴다 (추천) |
|---|---|---|
| 바꾸는 파일 | `catalog/views.py` · `templates/catalog/product_list.html` (2개) | `catalog/views.py` · `catalog/models.py` (2개) |
| 방식 | 뷰에서 재료 · 재고 · 별점을 상품마다 파이썬으로 계산해 새 이름으로 붙이고, 템플릿이 그 이름을 쓴다 | 뷰가 `select_related("category")` + `prefetch_related`(재료, 영업 매장 재고, 숨기지 않은 리뷰)를 하고, 속성 세 개는 미리 가져온 값이 있으면 그것으로 계산한다 |
| 템플릿 | 바뀐다 | 그대로 |
| R3 · R4 · R5 규칙 | 뷰와 모델 두 곳에 생긴다(상세 화면은 모델 규칙) | 모델 한 곳 |
| 상품 상세 화면 | 영향 없다 | `rating_summary`를 같이 쓰므로 영향권 |
| 예상 쿼리 | 약 5~6개로 고정 | 약 5~6개로 고정 |

- 추천은 B. 파일 수는 둘 다 2개라서 「적은 쪽」으로는 갈리지 않는다. 템플릿을 안 바꿔 화면 값과 형식이 그대로이고, 규칙이 한 곳에 남는다는 점으로 B를 골랐다. 비용은 상품 상세도 영향권이 되는 것이다.
- B의 주의점: `order_by("name")` · `filter(...)` · `aggregate(...)`는 prefetch를 쓰지 않으므로, 미리 가져온 값이 있을 때는 파이썬에서 이름순 정렬 · 합산 · 평균을 한다. 별점 반올림은 `ROUND_HALF_UP` 그대로(R5, `round()` 금지). 미리 가져온 값이 없는 곳(상세 화면)은 지금 방식으로 계산해 같은 값이 나오게 한다.
- 예상 쿼리: 상품 1 + 재료 1 + 재고 1 + 리뷰 1 + `category_nav` 1 = 5개(종류 선택 시 6개). 재현 테스트 G1의 「8개 이하」 안이다. 계산한 값이고 실제는 `check.py 1 --label after`로 확인한다.

## 4. 영향 범위 — 지킬 기능

| 바꿀 코드 | 영향을 받는 기능 | 근거 |
|---|---|---|
| `views.py:product_list` | 목록에 나오는 상품 · 순서 · 종류 이름 (R1 · R2), 바뀐 재고 · 리뷰가 다음 요청에 바로 보임 (R7) | `product_list.html:17-27` |
| `models.py:ingredient_names` | 목록의 주요 재료 칸 (R3) | `product_list.html:23` |
| `models.py:stock_total` | 목록의 재고 · 품절 칸 (R4) | `product_list.html:24-26` |
| `models.py:rating_summary` | 목록의 별점 칸 (R5) | `product_list.html:27` |
| `models.py:rating_summary` | 상품 상세의 리뷰 머리 별점 (새 기능 — 지킬 기능 표에 없음) | `product_detail.html:21` |

- 함께 영향받는 화면: 상품 상세 `/products/<slug>/`(별점). 홈 `/` · 예약 화면은 세 속성을 쓰지 않는다(grep 확인).
- 건드리지 않을 파일: `templates/catalog/product_list.html` · `templates/catalog/product_detail.html` · `catalog/shop_views.py` · `catalog/seeding.py` · `bakery/diagnostics.py` · `harness/` · `docs/` · 제공 테스트 도구.
- 지킬 기능 후보: R1~R7 전부. 방법 B가 깨뜨리기 쉬운 것은 R3(정렬 · 3개 경계) · R4(휴업 매장 제외) · R5(숨김 제외 · 반올림) · R7(다음 요청 즉시 반영). 상품 상세의 별점은 `notes/keep-1.md`에 넣어야 한다. 지금 그 파일에는 예시 한 줄만 있다.

## 5. 확인하지 못한 것 (추측)

- B의 재료 이름순 파이썬 정렬이 DB 정렬(`order_by("name")`)과 같은 순서를 낸다고 본다(한글 음절은 코드값 순). 테스트로 확인해야 한다.
- 수정 후 쿼리 5~6개는 계산한 값이다.
