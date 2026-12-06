from django.db import transaction
from django.db.models import Q
from django.core.exceptions import ValidationError

from .models import Member
from apps.rooms.models import RoomAllocation
from apps.payments.services import ensure_bill_for_allocation


@transaction.atomic
def create_member_allocation(*, full_name='', phone_number='', bed, date_from, existing_member=None):
    if not bed.is_active or not bed.room.is_active or not bed.room.floor.branch.is_active:
        raise ValidationError('This bed belongs to an inactive room or branch.')
    phone = (phone_number or '').strip()
    if phone.upper() in {'NA', 'N/A', '-', 'NONE'}:
        phone = ''
    matches = list(Member.objects.filter(phone_number=phone).order_by('pk')) if phone and not existing_member else []
    if len(matches) > 1:
        raise ValidationError('This phone number is linked to multiple tenant records. Choose the existing tenant from the selector instead.')
    member = existing_member or (matches[0] if matches else None)
    if member and full_name and full_name.strip().casefold() != member.full_name.strip().casefold() and not existing_member:
        raise ValidationError(f'This phone number already belongs to {member.full_name}. Choose that tenant from the existing-tenant selector, or clear the phone number to add a different person.')
    if member and RoomAllocation.objects.filter(
        member=member, date_from__lte=date_from
    ).filter(Q(date_to__isnull=True) | Q(date_to__gte=date_from)).exists():
        raise ValidationError('This tenant already has an overlapping room allocation.')
    if RoomAllocation.objects.filter(
        bed=bed, date_from__lte=date_from
    ).filter(Q(date_to__isnull=True) | Q(date_to__gte=date_from)).exists():
        raise ValidationError('This bed is already occupied on the selected joining date.')
    if member is None:
        member = Member.objects.create(
            full_name=full_name.strip(), phone_number=phone,
            date_of_joining=date_from, is_active=True,
        )
    else:
        member.is_active = True
        member.save(update_fields=['is_active', 'updated_at'])
    allocation = RoomAllocation.objects.create(member=member, bed=bed, date_from=date_from)
    # New assignment immediately gets the current month's full per-person rent.
    ensure_bill_for_allocation(allocation)
    return member, allocation
