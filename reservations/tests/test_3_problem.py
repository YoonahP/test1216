"""문제 3 픽업 예약 — 재현 테스트(고치기 전에는 실패가 정상, 고친 뒤 통과).

맞다고 볼 값은 docs/rules-3.md(RP1 · RP6 · 결정 테이블 E2 · E3 · E8 · E9)로 계산한 값이다.
지금 화면 값(월요일 예약 완료 · 한도를 넘긴 예약 완료)을 정답으로 옮기지 않는다.

공통 조건: 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴 한도 12개, 지금 = 2026-12-01(화) 14:00 서울 시각.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
WALNUT = "walnut-campagne"


def over_limit(remaining):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {remaining}개)."


class ProblemTestCase(TestCase):
    def setUp(self):
        category = make_category("빵", "bread")
        self.walnut = make_product("호두 깜빠뉴", category, slug=WALNUT)
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)

    def book(self, quantity, pickup_date, pickup_time, store=None):
        with frozen_now(NOW):
            return reserve(self.client, store or self.store, WALNUT, quantity, pickup_date, pickup_time)["message"]

    def add_existing(self, quantity, pickup):
        return Reservation.objects.create(
            store=self.store, product=self.walnut, quantity=quantity, pickup_at=at(pickup), created_at=at(NOW)
        )

    def assert_accepted(self, message, before):
        self.assertTrue(message.startswith("예약 완료: 확인 번호 P"), f"받아야 하는데 화면 결과: 「{message}」")
        after = saved_counts()
        self.assertEqual(after["reservations"], before["reservations"] + 1)
        self.assertEqual(after["notifications"], before["notifications"] + 1)

    def assert_rejected(self, message, expected, before):
        self.assertEqual(message, expected)
        self.assertEqual(saved_counts(), before, "거절하면 아무것도 저장하지 않는다")


class ClosedWeekdayTests(ProblemTestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_monday_is_rejected_and_nothing_is_saved(self):
        # E2: 12-07(월) 11:00, 2개 → 휴무 안내
        before = saved_counts()
        message = self.book(2, "2026-12-07", "11:00")
        self.assert_rejected(message, "선택한 날(월요일)은 본점 휴무일입니다.", before)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-002
    def test_c1_open_sunday_is_accepted(self):
        # E3: 12-06(일) 11:00, 2개 → 예약 완료(일요일은 본점 휴무가 아니다)
        before = saved_counts()
        self.assert_accepted(self.book(2, "2026-12-06", "11:00"), before)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-003
    def test_c1_closed_day_message_comes_before_business_hours_message(self):
        # 제약 1: 휴무(RP1)가 영업시간(RP2)보다 먼저다. 월요일 07:59는 영업시간 밖이지만 휴무 안내 하나만 보인다
        before = saved_counts()
        self.assert_rejected(self.book(2, "2026-12-07", "07:59"), "선택한 날(월요일)은 본점 휴무일입니다.", before)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-004
    def test_c1_closed_weekday_follows_the_store_setting(self):
        # 일요일(6)이 휴무인 매장: 12-06(일)은 거절, 12-07(월)은 받는다. 요일 이름도 그 매장 설정대로 나온다
        sunday_store = make_pickup_store("서면점", opens=8, closes=20, closed_weekday=6)
        before = saved_counts()
        message = self.book(2, "2026-12-06", "11:00", store=sunday_store)
        self.assert_rejected(message, "선택한 날(일요일)은 서면점 휴무일입니다.", before)
        self.assert_accepted(self.book(2, "2026-12-07", "11:00", store=sunday_store), before)


class DailyLimitTests(ProblemTestCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_over_limit_at_a_different_time_is_rejected(self):
        # E8: 12-02 11:00에 10개가 있을 때 12:00에 3개 → 10 + 3 = 13 > 12 → 남은 수량 2개 안내
        self.add_existing(10, "2026-12-02 11:00")
        before = saved_counts()
        self.assert_rejected(self.book(3, "2026-12-02", "12:00"), over_limit(2), before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-002
    def test_c2_exactly_filling_the_limit_at_a_different_time_is_accepted(self):
        # E9: 같은 조건에서 12:00에 2개 → 10 + 2 = 12 ≤ 12 → 예약 완료
        self.add_existing(10, "2026-12-02 11:00")
        before = saved_counts()
        self.assert_accepted(self.book(2, "2026-12-02", "12:00"), before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-003
    def test_c2_reservation_on_another_day_is_not_counted(self):
        # 12-03 11:00에 10개가 있어도 12-02 12:00의 10개는 그날 합계 0 + 10 ≤ 12 → 예약 완료
        self.add_existing(10, "2026-12-03 11:00")
        before = saved_counts()
        self.assert_accepted(self.book(10, "2026-12-02", "12:00"), before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-004
    def test_c2_each_accepted_reservation_counts_for_the_next_one(self):
        # 11:00 10개 + 12:00 2개 = 12(한도를 채움) → 13:00에 1개는 10 + 2 + 1 = 13 > 12 → 남은 수량 0개
        self.add_existing(10, "2026-12-02 11:00")
        before = saved_counts()
        self.assert_accepted(self.book(2, "2026-12-02", "12:00"), before)
        before = saved_counts()
        self.assert_rejected(self.book(1, "2026-12-02", "13:00"), over_limit(0), before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-005
    def test_c2_early_morning_reservation_counts_on_the_same_seoul_day(self):
        # 12-02 08:00(서울)은 UTC로는 12-01 23:00이다. 그래도 12-02의 합계에 든다: 10 + 3 = 13 > 12
        self.add_existing(10, "2026-12-02 08:00")
        before = saved_counts()
        self.assert_rejected(self.book(3, "2026-12-02", "19:30"), over_limit(2), before)

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-006
    def test_c2_next_day_early_morning_reservation_is_not_counted(self):
        # 12-03 08:00(서울)은 UTC로는 12-02 23:00이다. 12-02의 합계에 들지 않는다: 0 + 10 ≤ 12 → 예약 완료
        self.add_existing(10, "2026-12-03 08:00")
        before = saved_counts()
        self.assert_accepted(self.book(10, "2026-12-02", "19:30"), before)
