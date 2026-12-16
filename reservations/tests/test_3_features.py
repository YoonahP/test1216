"""문제 3 픽업 예약 — 지킬 기능 회귀 테스트.

맞다고 볼 값은 docs/rules-3.md(RP1~RP6 · 제약 사항 · 결정 테이블)로 계산한 값이다. 지금 화면 값을 베끼지 않는다.
데이터는 notes/keep-3.md 「정답 데이터셋」대로 작게 만든다. 화면에 보이는 글자(결과 문구 · 예약 현황 표)와
저장된 예약 · 알림 수로 확인한다.

공통 조건: 본점 08:00~20:00, 월요일 휴무, 지금 = 2026-12-01(화) 14:00 서울 시각.
픽업 날짜는 화~토(12-01 ~ 12-05, 12-08)로 잡는다 — 월요일 · 일요일은 이번에 고칠 휴무 요일 판단이 걸려 있어
재현 테스트(test_3_problem.py)가 맡는다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Notification, Reservation
from reservations.tests.flow import at, frozen_now, make_pickup_store, reserve, saved_counts

NOW = "2026-12-01 14:00"
WALNUT = "walnut-campagne"
PLAIN = "plain-bread"

MSG_HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
MSG_LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
MSG_DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
MSG_QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."


def over_limit(remaining):
    return f"선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {remaining}개)."


class PickupTestCase(TestCase):
    def setUp(self):
        category = make_category("빵", "bread")
        self.walnut = make_product("호두 깜빠뉴", category, slug=WALNUT)
        self.plain = make_product("기본 식빵", category, slug=PLAIN)
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)

    def book(self, quantity, pickup_date, pickup_time, slug=WALNUT):
        with frozen_now(NOW):
            return reserve(self.client, self.store, slug, quantity, pickup_date, pickup_time)["message"]

    def add_existing(self, quantity, pickup, product=None):
        """화면으로 받은 것과 같은 모양의 먼저 있던 예약 하나를 저장해 둔다."""
        return Reservation.objects.create(
            store=self.store, product=product or self.walnut, quantity=quantity, pickup_at=at(pickup), created_at=at(NOW)
        )

    def set_limit(self, limit, product=None):
        DailyCapacity.objects.create(store=self.store, product=product or self.walnut, daily_limit=limit)

    def assert_accepted(self, message, before):
        self.assertTrue(message.startswith("예약 완료: 확인 번호 P"), f"받아야 하는데 화면 결과: 「{message}」")
        after = saved_counts()
        self.assertEqual(after["reservations"], before["reservations"] + 1, "예약이 1건 늘어야 한다")
        self.assertEqual(after["notifications"], before["notifications"] + 1, "알림이 1건 늘어야 한다")

    def assert_rejected(self, message, expected, before):
        self.assertEqual(message, expected)
        self.assertEqual(saved_counts(), before, "거절하면 아무것도 저장하지 않는다")


class FeatureTests(PickupTestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saves_one_reservation_and_one_notification(self):
        message = self.book(2, "2026-12-02", "11:00")
        self.assertTrue(re.fullmatch(r"예약 완료: 확인 번호 P\d{5}", message), message)
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})
        reservation = Reservation.objects.get()
        self.assertEqual(reservation.quantity, 2)
        self.assertEqual(reservation.pickup_at, at("2026-12-02 11:00"))
        self.assertIn(reservation.confirmation_code, message)
        note = Notification.objects.get().message
        self.assertIn(reservation.confirmation_code, note)
        self.assertIn("본점", note)
        self.assertIn("호두 깜빠뉴", note)
        self.assertIn("2개", note)

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_inside_hours_until_30_minutes_before_closing(self):
        # (시각, 받나) — 여는 시각 08:00 · 마감 30분 전 19:30은 받고, 한 칸 넘은 07:59 · 19:31은 안내한다
        for pickup_time, accepted in [("08:00", True), ("19:30", True), ("07:59", False), ("19:31", False), ("19:45", False)]:
            with self.subTest(pickup_time=pickup_time):
                before = saved_counts()
                message = self.book(2, "2026-12-02", pickup_time)
                if accepted:
                    self.assert_accepted(message, before)
                else:
                    self.assert_rejected(message, MSG_HOURS, before)

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_from_two_hours_ahead(self):
        # 지금 14:00 → 정확히 2시간 뒤 16:00은 받고, 15:59 · 15:30은 안내한다
        for pickup_time, accepted in [("16:00", True), ("15:59", False), ("15:30", False)]:
            with self.subTest(pickup_time=pickup_time):
                before = saved_counts()
                message = self.book(2, "2026-12-01", pickup_time)
                if accepted:
                    self.assert_accepted(message, before)
                else:
                    self.assert_rejected(message, MSG_LEAD, before)

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_date_within_seven_days(self):
        # 오늘 12-01(화)과 7일째 12-08(화)은 받고, 8일째 12-09(수)는 안내한다
        for pickup_date, pickup_time, accepted in [
            ("2026-12-01", "16:00", True),
            ("2026-12-08", "11:00", True),
            ("2026-12-09", "11:00", False),
        ]:
            with self.subTest(pickup_date=pickup_date):
                before = saved_counts()
                message = self.book(2, pickup_date, pickup_time)
                if accepted:
                    self.assert_accepted(message, before)
                else:
                    self.assert_rejected(message, MSG_DAYS, before)

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        # 날짜를 나누어 하루 한도(20)에 걸리지 않게 한다. 1개 · 10개는 받고, 0개 · 11개는 안내한다
        for quantity, pickup_date, accepted in [
            (1, "2026-12-02", True),
            (10, "2026-12-03", True),
            (0, "2026-12-04", False),
            (11, "2026-12-04", False),
        ]:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                message = self.book(quantity, pickup_date, "11:00")
                if accepted:
                    self.assert_accepted(message, before)
                else:
                    self.assert_rejected(message, MSG_QUANTITY, before)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_daily_limit_shows_remaining_quantity(self):
        self.set_limit(12)
        self.add_existing(10, "2026-12-02 11:00")
        before = saved_counts()
        # 10 + 3 = 13 > 12 → 안내(남은 수량 2개), 저장 안 함
        self.assert_rejected(self.book(3, "2026-12-02", "11:00"), over_limit(2), before)
        # 10 + 2 = 12 ≤ 12 → 한도를 딱 채우는 예약은 받는다
        self.assert_accepted(self.book(2, "2026-12-02", "11:00"), before)

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-002
    def test_rp6_default_limit_is_20_without_capacity_row_and_products_are_separate(self):
        # 식빵은 한도 행이 없어 기본 20. 호두의 한도(12)와 예약은 식빵과 따로 센다
        self.set_limit(12)
        self.add_existing(18, "2026-12-02 11:00", product=self.plain)
        self.add_existing(12, "2026-12-02 11:00", product=self.walnut)
        before = saved_counts()
        self.assert_rejected(self.book(3, "2026-12-02", "11:00", slug=PLAIN), over_limit(2), before)
        self.assert_accepted(self.book(2, "2026-12-02", "11:00", slug=PLAIN), before)
        before = saved_counts()
        self.assert_rejected(self.book(1, "2026-12-02", "11:00", slug=WALNUT), over_limit(0), before)

    # 기능: 여러 규칙을 함께 어겨도 안내는 우선순위가 가장 높은 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    def test_prio_only_highest_priority_message_is_shown(self):
        # 우선순위: 수량(RP5) → 날짜 범위(RP4) → 휴무(RP1) → 영업시간(RP2) → 2시간(RP3) → 한도(RP6)
        # 휴무와의 순서는 휴무 판단이 지금 틀려서 재현 테스트(C1)가 확인한다
        self.set_limit(12)
        self.add_existing(12, "2026-12-01 18:00")
        cases = [
            ("수량 11 + 8일째 + 07:59 → 수량", 11, "2026-12-09", "07:59", MSG_QUANTITY),
            ("수량 2 + 8일째 + 07:59 → 날짜 범위", 2, "2026-12-09", "07:59", MSG_DAYS),
            ("날짜 범위 밖이면서 월요일 07:59 → 날짜 범위", 2, "2026-12-14", "07:59", MSG_DAYS),
            ("오늘 07:59(영업시간 밖 + 2시간 안) → 영업시간", 2, "2026-12-01", "07:59", MSG_HOURS),
            ("오늘 15:00(2시간 안 + 한도 초과) → 2시간", 3, "2026-12-01", "15:00", MSG_LEAD),
        ]
        for label, quantity, pickup_date, pickup_time, expected in cases:
            with self.subTest(label):
                before = saved_counts()
                self.assert_rejected(self.book(quantity, pickup_date, pickup_time), expected, before)

    # 기능: 예약 접수 화면 아래 「예약 현황」 표가 날짜 · 매장 · 상품별 합계와 한도 초과를 보여 준다 (ST) · F-PICKUP-010 · T-PICKUP-010-FUNC-001
    def test_st_status_table_shows_totals_and_over_limit(self):
        with frozen_now(NOW):
            self.assertIn("아직 예약이 없습니다.", self.client.get("/reservations/new/").content.decode("utf-8"))
        self.set_limit(12)
        self.add_existing(5, "2026-12-02 08:00")  # 서울 08:00은 UTC로는 전날 — 그래도 12-02 한 줄이다
        self.add_existing(7, "2026-12-02 19:30")
        self.add_existing(10, "2026-12-03 11:00")
        self.add_existing(3, "2026-12-03 12:00")
        self.add_existing(20, "2026-12-03 11:00", product=self.plain)
        rows = self.status_rows()
        self.assertEqual(len(rows), 3, f"묶음 3개(12-02 호두 · 12-03 호두 · 12-03 식빵)여야 한다: {rows}")
        store_label = "본점 (08:00~20:00, 월요일 휴무)"
        self.assertEqual(
            rows[("12-02(수)", "호두 깜빠뉴")],
            {"store": store_label, "total": "12개", "limit": "12개", "state": "정상"},
        )
        self.assertEqual(
            rows[("12-03(목)", "호두 깜빠뉴")],
            {"store": store_label, "total": "13개", "limit": "12개", "state": "한도 초과"},
        )
        self.assertEqual(
            rows[("12-03(목)", "기본 식빵")],
            {"store": store_label, "total": "20개", "limit": "20개", "state": "정상"},
        )
        # 화면으로 예약하면 그 날짜 줄이 바로 늘어난다
        self.assertTrue(self.book(1, "2026-12-04", "11:00", slug=PLAIN).startswith("예약 완료"))
        rows = self.status_rows()
        self.assertEqual(rows[("12-04(금)", "기본 식빵")]["total"], "1개")
        self.assertEqual(rows[("12-04(금)", "기본 식빵")]["state"], "정상")

    def status_rows(self):
        with frozen_now(NOW):
            html = self.client.get("/reservations/new/").content.decode("utf-8")
        cells = re.findall(r'data-col="(\w+)">(.*?)</td>', html, flags=re.S)
        rows = {}
        for i in range(0, len(cells), 6):
            row = {name: " ".join(re.sub(r"<[^>]+>", "", value).split()) for name, value in cells[i:i + 6]}
            rows[(row["date"], row["product"])] = {k: row[k] for k in ("store", "total", "limit", "state")}
        return rows
