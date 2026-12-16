# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약

## 요청 주소와 따라간 코드
`/reservations/new/` (POST) → `reservations/urls.py:8` → `reservations/views.py:reservation_new`(18~84줄). 입력 해석(30~39) → 규칙 판단(47~70) → 저장과 알림(78~84).

## 원인 — 서로 독립인 두 곳
1. **휴무 요일 비교** (`reservations/views.py:51`)
   `int(pickup_date.strftime("%w")) == setting.closed_weekday`
   - `%w`는 일요일=0, 월요일=1, … 토요일=6이다. `closed_weekday`(`reservations/models.py:14`)는 월요일=0 … 일요일=6이다. 번호 체계가 달라 비교가 어긋난다.
   - 월요일(12-07): %w=1, closed_weekday=0, 같지 않아 휴무 분기를 지나 받아진다.
   - 일요일(12-06): %w=0, closed_weekday=0, 같아서 `WEEKDAYS[0]`로 만든 「선택한 날(월요일)은 본점 휴무일입니다.」로 거절된다(52줄).
   - 같은 앱의 `status.py:30`은 `weekday()`(월=0)를 쓴다. 이 식만 기준이 다르다.
2. **하루 한도 합계** (`reservations/views.py:66`)
   `Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`
   - 일시가 완전히 같은 예약만 더한다. 그날 합계여야 한다(RP6).
   - 12-02 11:00에 10개가 있고 12:00에 3개를 요청하면 12:00 예약은 0개로 읽혀 already=0, 0+3 ≤ 12라 받아진다. 시각을 바꿀 때마다 새로 12개를 받으므로 20개까지 간다.

## 두 증상은 한 원인인가
아니다. 요일 번호 해석(51줄)과 조회 조건의 범위(66줄)는 읽는 값과 식이 다르다. 휴무는 RP1 분기, 한도는 마지막 else의 RP6 분기에 있어 한쪽을 고쳐도 다른 쪽 결과는 변하지 않는다. 한 요청으로 묶인 것은 같은 함수 · 같은 화면이기 때문이다.

## 재현 표에서 규칙과 같게 나온 행
- 「한도를 딱 채우는 수량」(12:00에 2개): already=0이라 0+2 ≤ 12로 받아진다. 합계를 못 세서 우연히 규칙(10+2=12 예약 완료)과 같다.
- 「다른 날」(12-03에 10개, 12-02 12:00에 10개): pickup_at이 달라 already=0이라 0+10 ≤ 12로 받아진다. 날짜가 다르면 세지 않는 것이 규칙이라 고친 뒤에도 같다(우연히 같은 것).

## 추측(원인으로 적지 않는다)
- 시간대 · 날짜 해석: `TIME_ZONE="Asia/Seoul"`(`bakery/settings.py:59`)이고 `make_aware`가 같은 시간대를 쓰므로 일요일 · 월요일 결과를 설명하지 못한다.
- `status.py` 표시: `status.py:25`는 서울 날짜로 하루 합계를 더해 이미 맞게 보여 준다(한도 초과 표시는 원인이 아니라 결과다).

## 고칠 방법 비교
| 항목 | 방법 A (추천) | 방법 B |
|---|---|---|
| 바뀌는 파일 | `reservations/views.py` 1개 | `reservations/views.py` + 새 규칙 모듈, 2개 |
| 방식 | 51줄을 `pickup_date.weekday() == setting.closed_weekday`로, 66줄을 서울 시각 기준 그날 하루 범위(날짜 시작 이상 · 다음 날 시작 미만) 합계로 제자리 수정 | 규칙 판단 전체를 새 모듈로 옮기고 그 안에서 같은 두 식을 고침 |
| 화면 값에 주는 영향 | 월요일 거절, 일요일 허용, 같은 날 합계 거절. 문구 · 숫자 · 우선순위는 그대로 | 같다 |
| 규칙이 놓이는 곳 | 지금처럼 뷰 안 | 새 모듈 |
| 함께 영향받는 화면 | 없다(판단 코드는 이 화면뿐) | 없다 |
| 제약 사항 | 지킴(제약 1 · 3 그대로) | 지킴, 다만 이번 원인과 무관한 구조 변경이 섞임 |

파일이 적은 A를 추천한다.

## 수정 파일
reservations/views.py

## 건드리지 않을 파일
reservations/models.py · reservations/status.py · reservations/seeding.py · reservations/urls.py · templates/reservations/new.html · done.html · _status.html · bakery/settings.py · bakery/diagnostics.py · catalog/ 전체

## 함께 영향받는 화면
없다. 요일 비교와 하루 한도 합계는 `views.py:51~52` · `views.py:66`에서만 판단에 쓰인다. 같은 화면 아래 「예약 현황」 표(`status.py`)는 코드는 그대로지만, 한도를 넘는 예약이 저장되지 않아 「한도 초과」 줄이 생기지 않는다.

## 영향 받는 기능
- 휴무 요일 거절 · 휴무가 아닌 요일 허용(C1, 새 기능)
- 하루 한도 판단(RP6, C2)
- 같은 if 연쇄의 RP5 · RP4 · RP2 · RP3 규칙과 PRIO
- 예약 1건 · 알림 1건 저장(OK)
- 「예약 현황」 표의 한도 초과 표시(새 기능)
- `notes/keep-3.md`에는 RP2(F-PICKUP-002)만 있고 나머지는 없다. 테스트로 지켜야 한다.
