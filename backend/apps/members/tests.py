from datetime import date

from django.test import TestCase

from apps.branches.models import Branch, Floor
from apps.rooms.models import Room, Bed
from .models import Member
from .services import create_member_allocation


class OptionalPhoneAllocationTests(TestCase):
    def setUp(self):
        branch = Branch.objects.create(name='Optional Phone Test', address='Test')
        floor = Floor.objects.create(branch=branch, floor_number='1')
        room = Room.objects.create(floor=floor, room_number='101', capacity=2)
        self.bed1 = Bed.objects.create(room=room, bed_number='1')
        self.bed2 = Bed.objects.create(room=room, bed_number='2')

    def test_existing_tenant_can_be_reassigned_without_creating_duplicate(self):
        existing = Member.objects.create(full_name='Existing Tenant', phone_number='', date_of_joining=date(2026, 1, 1))
        assigned, _ = create_member_allocation(
            full_name='', phone_number='', bed=self.bed1,
            date_from=date(2026, 12, 1), existing_member=existing,
        )
        self.assertEqual(assigned.pk, existing.pk)
        self.assertEqual(Member.objects.count(), 1)

    def test_na_phone_creates_distinct_tenants(self):
        one, _ = create_member_allocation(
            full_name='Person One', phone_number='NA', bed=self.bed1,
            date_from=date(2026, 12, 1),
        )
        two, _ = create_member_allocation(
            full_name='Person Two', phone_number='NA', bed=self.bed2,
            date_from=date(2026, 12, 1),
        )
        self.assertNotEqual(one.pk, two.pk)
        self.assertEqual(one.phone_number, '')
        self.assertEqual(two.phone_number, '')
        self.assertEqual(Member.objects.count(), 2)
