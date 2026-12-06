from datetime import date, datetime
from decimal import Decimal

from django.test import TestCase
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.urls import reverse

from apps.branches.models import Branch, Floor
from apps.members.models import Member
from apps.rooms.models import Room, Bed, RoomAllocation, RoomFeeHistory
from .models import MonthlyBill, Payment, PaymentAllocation
from .services import ensure_bill_for_allocation, settle_bill


class PerTenantRentTests(TestCase):
    def setUp(self):
        self.branch = Branch.objects.create(name='Test Branch', address='Test')
        self.floor = Floor.objects.create(branch=self.branch, floor_number='1')
        self.room = Room.objects.create(floor=self.floor, room_number='101', capacity=2)
        self.bed1 = Bed.objects.create(room=self.room, bed_number='1')
        self.bed2 = Bed.objects.create(room=self.room, bed_number='2')
        RoomFeeHistory.objects.create(room=self.room, monthly_fee=Decimal('6000.00'), effective_from=date(2026, 1, 1))
        self.member1 = Member.objects.create(full_name='Tenant One', phone_number='', date_of_joining=date(2026, 12, 1))
        self.member2 = Member.objects.create(full_name='Tenant Two', phone_number='', date_of_joining=date(2026, 12, 1))

    def test_each_tenant_gets_full_room_rent(self):
        a1 = RoomAllocation.objects.create(member=self.member1, bed=self.bed1, date_from=date(2026, 12, 1))
        a2 = RoomAllocation.objects.create(member=self.member2, bed=self.bed2, date_from=date(2026, 12, 1))
        b1, created1 = ensure_bill_for_allocation(a1, date(2026, 12, 1))
        b2, created2 = ensure_bill_for_allocation(a2, date(2026, 12, 1))
        self.assertTrue(created1)
        self.assertTrue(created2)
        self.assertEqual(b1.amount_due, Decimal('6000.00'))
        self.assertEqual(b2.amount_due, Decimal('6000.00'))

    def test_settle_bill_records_only_balance_and_is_idempotent(self):
        bill = MonthlyBill.objects.create(member=self.member1, room=self.room,
                                          billing_month=date(2026, 12, 1), amount_due=Decimal('6000.00'))
        partial = Payment.objects.create(amount=Decimal('2000.00'), payment_method='cash',
                                         payment_date=timezone.make_aware(datetime(2026, 12, 2, 10, 0)))
        PaymentAllocation.objects.create(payment=partial, bill=bill, amount=Decimal('2000.00'))
        _, payment, created = settle_bill(bill.pk)
        self.assertTrue(created)
        self.assertEqual(payment.amount, Decimal('4000.00'))
        _, duplicate, created_again = settle_bill(bill.pk)
        self.assertFalse(created_again)
        self.assertIsNone(duplicate)
        self.assertEqual(PaymentAllocation.objects.filter(bill=bill).count(), 2)

    def test_bill_unique_per_tenant_and_month(self):
        MonthlyBill.objects.create(member=self.member1, room=self.room,
                                   billing_month=date(2026, 12, 1), amount_due=Decimal('6000.00'))
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MonthlyBill.objects.create(member=self.member1, room=self.room,
                                           billing_month=date(2026, 12, 1), amount_due=Decimal('6000.00'))


class QuickPaidEndpointTests(TestCase):
    def test_mark_paid_requires_post(self):
        response = self.client.get(reverse('payments:bill_mark_paid', args=[999]))
        self.assertEqual(response.status_code, 302)
