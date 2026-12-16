# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

근거는 직접 열어 본 코드(파일:줄)와 `harness/results/2/measure-repro.json`(재현 측정)이다. 이 분석은 코드를 고치지 않았다.

## 요청 주소에서 따라간 코드
- 목록 `/products/` → `catalog/views.py:product_list` → `templates/catalog/product_list.html:22` → 필터 `member_price` (`catalog/templatetags/member.py:14-18`)
- 상세 `/products/<slug>/` → `catalog/urls.py:10` → `catalog/shop_views.py:product_detail` (17-19) → `templates/catalog/product_detail.html:9`
- 장바구니 `/cart/` → `catalog/urls.py:12` → `shop_views.py:cart_view` (59-75) → `templates/catalog/cart.html:13`
- 주문 `/order/` → `catalog/urls.py:15` → `shop_views.py:order_create` (79-101) → 완료 `/order/<번호>/` → `order_complete` → `templates/catalog/order_complete.html:12`
- 배너 → `templates/base.html:57`이 포함하는 `templates/partials/header_extra.html:11` (모든 화면)

## 원인
회원가 계산식이 화면마다 따로 있다.

| 화면 | 식 (호두 깜빠뉴 정가 4,350원, 골드 10%) | 값 | 설정 참조 |
|---|---|---|---|
| 목록 `member.py:16-18` | 4350 × (100−10) // 100 = 3915 → 3915 − 3915 % 10 | 3,910원 | 예 |
| 상세 `shop_views.py:17-19` | 목록과 같은 식 | 3,910원 | 예 |
| 장바구니 `shop_views.py:70` | `Decimal(4350 * 0.9)` = 3915.0 → `.quantize(Decimal("1E1"), ROUND_HALF_UP)` = 391.5 → 392 → 3920 | **3,920원** (합계 3,920 × 2 = 7,840원) | 아니오(0.9) |
| 주문 `shop_views.py:92` | `int(4350 * 0.9) // 10 * 10` = 3915 // 10 * 10 | 3,910원 (합계 7,820원) | 아니오(0.9) |
| 배너 `header_extra.html:11` | 「골드 회원 10% 할인」 글자를 직접 적음 | 10% | 아니오 |

- 사람이 본 3,910원 · 3,920원 · 7,820원 · 7,840원이 위 식에서 모두 나온다.
- 장바구니만 「10원 미만 버림」이 아니라 「10원 단위 반올림」이다(P2 위반).
- 장바구니 · 주문 · 배너는 설정을 읽지 않아 할인율을 바꿔도 따라가지 않는다(재현 측정: 설정 반영 2/5, 제약 1 · 2 위반).

## 할인율을 15%로 바꾸려면 고칠 곳
지금 코드에서 직접 센 결과 4곳이다(재현 측정과 같다).
1. `bakery/settings.py:69` (운영팀이 바꾸는 값, 제약 3)
2. `catalog/shop_views.py:70` (장바구니 `0.9`)
3. `catalog/shop_views.py:92` (주문 `0.9`)
4. `templates/partials/header_extra.html:11` (배너 `10%`)

- 낡는 주석: `shop_views.py:69` · `:92`의 「10%」
- 이미 따라가는 곳: `shop_views.py:17` · `member.py:16`
- 끝자리 버림 규칙 중복: `shop_views.py:19` · `member.py:18` · `shop_views.py:92`

## 고칠 방법 비교
| | 방법 A: 새 `catalog/pricing.py` | 방법 B: 기존 `member.py`를 한 곳으로 (추천) |
|---|---|---|
| 바꾸는 파일 | `pricing.py`(새) · `member.py` · `shop_views.py` · `context_processors.py` · `header_extra.html` = 5개 | `member.py` · `shop_views.py` · `header_extra.html` = 3개 |
| 방식 | 계산 · 할인율 함수를 새 파일에 두고 모두 가져다 쓴다. 배너는 컨텍스트로 할인율을 넘긴다 | `member.py`에 할인율 함수를 더하고 회원가 함수를 뷰가 가져다 쓴다. 배너는 같은 모듈의 필터로 할인율을 받는다 |
| 화면 값에 주는 영향 | 같다(상세 3,910원 · 장바구니 3,910원 · 합계 7,820원) | 같다 |
| 규칙이 놓이는 곳 | `pricing.py` 한 곳 | `member.py` 한 곳 |
| 설정 참조 | 1곳(G2 맞음) | 1곳(G2 맞음) |
| 제약 1~4 | 어기지 않음 | 어기지 않음 |
| 단점 | 파일이 2개 더 늘어난다 | 뷰가 템플릿 태그 모듈을 가져다 쓰는 구조가 어색하다(추측) |

추천: 방법 B(바꾸는 파일이 3개로 더 적고 화면 값은 같다). 어색함이 싫으면 방법 A를 고른다.

## 수정 파일
`catalog/templatetags/member.py` · `catalog/shop_views.py` · `templates/partials/header_extra.html`

## 건드리지 않을 파일
- `bakery/settings.py` (제약 3: 할인율 값은 운영팀이 바꾼다)
- `catalog/context_processors.py` · `catalog/views.py` · `catalog/models.py`
- `templates/base.html` · `templates/catalog/` 아래 네 템플릿
- `catalog/templatetags/bakery_format.py` (금액 표시 형식, 제약 4)
- seed · `bakery/diagnostics.py` · 테스트 · `harness/` · `docs/`

## 함께 영향받는 화면
- 상품 목록의 회원가 칸 (`member_price` 필터)
- 상품 상세의 회원가
- 장바구니의 단가 · 줄 금액 · 합계
- 주문 완료의 단가 · 합계와 저장되는 주문 금액
- 모든 화면 머리글의 골드 배너 (`base.html:57`이 `header_extra.html`을 포함)

## 영향받는 기능
- P1: 일반 등급 정가 표시. 같은 코드를 지난다. keep-2.md의 F-PRICING-001
- P2: 골드 회원가. keep-2.md에 없음
- P3: 줄 금액 · 합계. keep-2.md에 없음
- P4: 헤더 배너 할인율. keep-2.md에 없음
- C1 · G1 · G2: 재현 테스트가 맡음

keep-2.md에는 F-PRICING-001만 있다. 나머지는 ★ 줄로 더해 테스트로 지켜야 한다.

## 추측
- 수정 뒤 값(상세 3,910원 · 장바구니 3,910원 · 합계 7,820원, 15%일 때 3,690원)은 규칙으로 계산한 값이다. 고친 뒤 실제로 돌려 확인한다.
