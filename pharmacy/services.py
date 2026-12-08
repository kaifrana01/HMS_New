from django.urls import reverse
from django.core.cache import cache
from django.db.models import F
from core.models import Notification


def is_low_stock(item):
    return item.stock <= item.buffer


def sync_pharmacy_stock_notifications(force=False):
    """Sync low stock notifications with throttling to avoid DB thrashing on page loads."""
    # Run at most once every 5 minutes unless explicitly forced (e.g. after dispensing/purchase)
    cache_key = 'pharmacy_stock_sync_throttle'
    if not force and cache.get(cache_key):
        return

    from pharmacy.models import PharmacyItem

    # Filter in SQL: only active items where stock <= buffer
    low_stock_items = list(
        PharmacyItem.objects.filter(is_active=True, stock__lte=F('buffer'))
    )
    active_refs = {f'pharmacy_low_{item.pk}' for item in low_stock_items}

    # Fetch existing active low stock notification reference IDs in 1 query
    existing_refs = set(
        Notification.objects.filter(
            notification_type=Notification.TYPE_PHARMACY_LOW,
            reference_id__in=active_refs,
        ).values_list('reference_id', flat=True)
    )

    new_notifs = []
    for item in low_stock_items:
        ref = f'pharmacy_low_{item.pk}'
        if ref not in existing_refs:
            new_notifs.append(
                Notification(
                    reference_id=ref,
                    title=f'Low Stock: {item.name}',
                    message=(
                        f'{item.name} has only {item.stock} units left '
                        f'(buffer: {item.buffer}). Please reorder immediately.'
                    ),
                    notification_type=Notification.TYPE_PHARMACY_LOW,
                    link=reverse('pharmacy:items'),
                )
            )

    if new_notifs:
        Notification.objects.bulk_create(new_notifs, ignore_conflicts=True)

    # Mark resolved notifications as read in 1 query
    Notification.objects.filter(
        notification_type=Notification.TYPE_PHARMACY_LOW,
        is_read=False,
    ).exclude(reference_id__in=active_refs).update(is_read=True)

    cache.set(cache_key, True, timeout=300)


def notify_prescription_medicine(line):
    from pharmacy.models import PharmacyItem

    item = line.pharmacy_item
    stock_msg = ''
    ntype = Notification.TYPE_PRESCRIPTION
    if item and is_low_stock(item):
        stock_msg = f' Only {item.stock} in stock (required: {line.quantity}).'
        line.status = line.STATUS_LOW_STOCK
        line.save(update_fields=['status'])

    ref = f'prescription_med_{line.pk}'
    Notification.objects.get_or_create(
        reference_id=ref,
        defaults={
            'title': f'Medicine required: {line.medicine_name}',
            'message': (
                f'Patient {line.prescription.patient.name} (UHID {line.prescription.patient.uhid}) '
                f'needs {line.medicine_name} x{line.quantity}.{stock_msg}'
            ),
            'notification_type': ntype,
            'link': reverse('prescription:detail', args=[line.prescription.opd_visit_id]),
        },
    )


def match_pharmacy_item(medicine_name):
    from pharmacy.models import PharmacyItem
    name = medicine_name.strip()
    item = PharmacyItem.objects.filter(name__iexact=name, is_active=True).first()
    if item:
        return item
    return PharmacyItem.objects.filter(name__icontains=name.split()[0], is_active=True).first()
