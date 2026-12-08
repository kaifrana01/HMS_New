from uhid.models import Patient
from opd.models import OPDVisit
from ipd.models import IPDAdmission
from prescription.models import Prescription
from lab.models import LabInvestigation


def get_patient(uhid):
    return Patient.objects.filter(uhid=uhid).first()


def patient_records(patient):
    records = []
    def add(text, label, date=''):
        if text and str(text).strip():
            records.append((f'{label} ({date}): {text}', {'source': label, 'date': str(date), 'patient_id': patient.pk}))

    add(f'Name: {patient.name}; UHID: {patient.uhid}; age: {patient.age_display}; gender: {patient.gender}; blood group: {patient.blood_group}', 'Patient demographics')
    # This schema currently has no allergy field: do not imply allergies were checked.
    add('Allergy information is not recorded in the available patient profile.', 'Patient profile')

    for visit in OPDVisit.objects.filter(patient=patient).order_by('-date')[:30]:
        add(f'OPD {visit.opd_no}; doctor: {visit.doctor_name}; referral: {visit.referral}', f'OPD visit {visit.opd_no}', visit.date)
        try:
            rx = visit.prescription
        except Prescription.DoesNotExist:
            rx = None
        if rx:
            add(f'Recorded diagnosis: {rx.diagnosis}; medicines on existing prescription: {rx.medicines}; advice: {rx.advice}', f'Prescription for {visit.opd_no}', visit.date)

    for admission in IPDAdmission.objects.filter(patient=patient).order_by('-date')[:20]:
        add(f'IPD {admission.ipd_no}; status: {admission.status}; category: {admission.category}; consultant: {admission.consultant}; recorded diagnosis: {admission.diagnosis}', f'IPD admission {admission.ipd_no}', admission.date)

    bills = LabInvestigation.objects.filter(patient=patient).order_by('-test_date').prefetch_related('items__results', 'items__test')[:30]
    for bill in bills:
        for item in bill.items.all():
            results = list(item.results.all())
            if results:
                for result in results:
                    add(f'{item.test.name}: result={result.result_value}; unit={result.unit or "not recorded"}; reference range={result.reference_range or "not recorded"}', f'Lab report {bill.bill_no}', bill.test_date)
            else:
                add(f'Test ordered: {item.test.name}; result not recorded', f'Lab report {bill.bill_no}', bill.test_date)
    return records
