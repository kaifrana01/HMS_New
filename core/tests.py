"""
Comprehensive Security Unit Tests for ShantiVeer HMS.
Validates all defensive remediations implemented across the application.
"""
from io import BytesIO
from django.test import TestCase, RequestFactory
from rest_framework.test import APIClient
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.exceptions import ValidationError
from django.contrib.auth.models import User, Group
from django.urls import reverse

from core.validators import (
    validate_document_file,
    validate_image_file,
    sanitize_filename,
    MAX_DOCUMENT_SIZE_BYTES,
    MAX_IMAGE_SIZE_BYTES,
)
from accounts.forms import UserBasicForm
from masterdata.models import Doctor, TestInterpretation
from core.models import Bed, MedicalAssistantAudit
from opd.models import OPDVisit
from prescription.models import Prescription, PrescriptionMedicine
from pharmacy.models import PharmacyItem
from uhid.models import Patient
import datetime


class SecurityValidatorsTestCase(TestCase):
    """Test suite for file upload security validators (CWE-434, CWE-79)."""

    def test_sanitize_filename_prevents_path_traversal(self):
        self.assertEqual(sanitize_filename('../../etc/passwd.pdf'), 'passwd.pdf')
        self.assertEqual(sanitize_filename('..\\..\\windows\\system32\\cmd.exe'), 'cmd.exe')
        self.assertEqual(sanitize_filename('.hidden_file.pdf'), 'hidden_file.pdf')
        self.assertEqual(sanitize_filename('patient<script>test.png'), 'patientscripttest.png')

    def test_validate_document_allowed_formats(self):
        for name in ['report.pdf', 'scan.jpg', 'scan.jpeg', 'chart.png', 'doc.docx', 'summary.webp']:
            dummy_file = SimpleUploadedFile(name, b'Sample valid document content', content_type='application/octet-stream')
            try:
                validate_document_file(dummy_file)
            except ValidationError:
                self.fail(f"Valid document file {name} failed validation unexpectedly.")

    def test_validate_document_blocks_dangerous_formats(self):
        dangerous_names = [
            'exploit.html', 'payload.htm', 'vector.svg', 'script.php',
            'backdoor.py', 'malware.exe', 'agent.sh', 'macro.vbs',
            'shell.jsp', 'attack.cgi', 'vector.xml', 'no_extension'
        ]
        for name in dangerous_names:
            dummy_file = SimpleUploadedFile(name, b'<script>alert(1)</script>', content_type='text/html')
            with self.assertRaises(ValidationError, msg=f"Dangerous file {name} was not rejected!"):
                validate_document_file(dummy_file)

    def test_validate_document_size_limit(self):
        oversized = SimpleUploadedFile('large.pdf', b'A' * (MAX_DOCUMENT_SIZE_BYTES + 1024), content_type='application/pdf')
        with self.assertRaises(ValidationError):
            validate_document_file(oversized)

    def test_validate_image_allowed_formats(self):
        for name in ['photo.jpg', 'photo.jpeg', 'photo.png', 'photo.webp']:
            dummy_file = SimpleUploadedFile(name, b'Sample image binary data', content_type='image/png')
            try:
                validate_image_file(dummy_file)
            except ValidationError:
                self.fail(f"Valid photo {name} failed validation unexpectedly.")

    def test_validate_image_blocks_svg_and_scripts(self):
        for name in ['vector.svg', 'xss.html', 'script.php', 'document.pdf']:
            dummy_file = SimpleUploadedFile(name, b'image content', content_type='image/svg+xml')
            with self.assertRaises(ValidationError, msg=f"Non-image format {name} was not rejected for image fields!"):
                validate_image_file(dummy_file)


class AccountSecurityTestCase(TestCase):
    """Test suite for user profile email collision and impersonation protection (CWE-284)."""

    def setUp(self):
        self.user1 = User.objects.create_user(username='doctor1', email='dr.neha@shantiveer.in', password='TestPassword123!')
        self.user2 = User.objects.create_user(username='nurse1', email='nurse.rita@shantiveer.in', password='TestPassword123!')

    def test_user_basic_form_rejects_duplicate_email(self):
        form_data = {'first_name': 'Rita', 'last_name': 'Nurse', 'email': 'dr.neha@shantiveer.in'}
        form = UserBasicForm(data=form_data, instance=self.user2)
        self.assertFalse(form.is_valid())
        self.assertIn('email', form.errors)
        self.assertIn('already in use', form.errors['email'][0])

    def test_user_basic_form_accepts_own_email(self):
        form_data = {'first_name': 'Rita', 'last_name': 'Updated', 'email': 'nurse.rita@shantiveer.in'}
        form = UserBasicForm(data=form_data, instance=self.user2)
        self.assertTrue(form.is_valid())


class StateMutationCSRFTestCase(TestCase):
    """Test suite for HTTP method enforcement on state-changing views (CWE-352)."""

    def setUp(self):
        self.admin_group, _ = Group.objects.get_or_create(name='Admin')
        self.admin_user = User.objects.create_superuser(username='admin_test', email='admin@test.in', password='AdminPassword123!')
        self.admin_user.groups.add(self.admin_group)

        self.doctor_group, _ = Group.objects.get_or_create(name='Doctor')
        self.doctor = Doctor.objects.create(name='Dr. Test Security', is_active=True)
        self.interp = TestInterpretation.objects.create(test_name='Security Test Test', interpretation='Normal')
        self.bed = Bed.objects.create(room_no='R-99', bed_no='B-99', status='Vacant')

        self.patient = Patient.objects.create(name='Test Patient', mobile='9876543210')
        self.visit = OPDVisit.objects.create(
            patient=self.patient,
            date=datetime.date.today(),
            time=datetime.time(10, 0),
            doctor_name='Dr. Test',
            fees=500,
        )
        self.item = PharmacyItem.objects.create(name='Test Paracetamol', stock=50, buffer=10)
        self.pres = Prescription.objects.create(opd_visit=self.visit)
        self.line = PrescriptionMedicine.objects.create(
            prescription=self.pres,
            medicine_name='Test Paracetamol',
            quantity=2,
            pharmacy_item=self.item,
        )

    def test_dispense_medicine_rejects_get_request(self):
        self.client.force_login(self.admin_user)
        url = reverse('prescription:dispense', kwargs={'line_id': self.line.id})
        response = self.client.get(url)
        # Should return 405 Method Not Allowed
        self.assertEqual(response.status_code, 405)
        # Verify stock was not deducted
        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, 50)

    def test_dispense_medicine_accepts_post_request(self):
        self.client.force_login(self.admin_user)
        url = reverse('prescription:dispense', kwargs={'line_id': self.line.id})
        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)
        self.item.refresh_from_db()
        self.assertEqual(self.item.stock, 48)

    def test_masterdata_doctor_toggle_rejects_get_request(self):
        self.client.force_login(self.admin_user)
        url = reverse('masterdata:doctor_toggle', kwargs={'pk': self.doctor.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)
        self.doctor.refresh_from_db()
        self.assertTrue(self.doctor.is_active)

    def test_masterdata_interpretation_delete_rejects_get_request(self):
        self.client.force_login(self.admin_user)
        url = reverse('masterdata:interpretation_delete', kwargs={'pk': self.interp.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)
        self.assertTrue(TestInterpretation.objects.filter(pk=self.interp.pk).exists())

    def test_bed_delete_rejects_get_request(self):
        self.client.force_login(self.admin_user)
        url = reverse('core:bed_delete', kwargs={'pk': self.bed.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, 405)
        self.assertTrue(Bed.objects.filter(pk=self.bed.pk).exists())


class PerformanceOptimizationsTestCase(TestCase):
    """Test suite for performance engineering & query count optimization."""

    def setUp(self):
        from django.core.cache import cache
        cache.clear()

        self.admin_group, _ = Group.objects.get_or_create(name='Admin')
        self.admin_user = User.objects.create_superuser(username='perf_admin', email='perf@test.in', password='PerfPassword123!')
        self.admin_user.groups.add(self.admin_group)

        self.patient = Patient.objects.create(name='Perf Patient', mobile='9876543211')
        self.visit = OPDVisit.objects.create(
            patient=self.patient,
            date=datetime.date.today(),
            time=datetime.time(11, 0),
            doctor_name='Dr. Fast',
            fees=500,
        )
        self.pres = Prescription.objects.create(opd_visit=self.visit)
        for i in range(5):
            item = PharmacyItem.objects.create(name=f'Perf Med {i}', stock=50, buffer=10)
            PrescriptionMedicine.objects.create(
                prescription=self.pres,
                medicine_name=f'Perf Med {i}',
                quantity=1,
                pharmacy_item=item,
            )

    def test_get_required_prescription_medicines_has_no_n_plus_one_queries(self):
        from core.services import get_required_prescription_medicines
        # Should execute in exactly 1 query because of select_related('prescription__opd_visit__patient', 'pharmacy_item')
        with self.assertNumQueries(1):
            results = get_required_prescription_medicines()
            self.assertTrue(len(results) >= 5)
            for r in results:
                self.assertIsNotNone(r['patient_name'])
                self.assertIsNotNone(r['stock'])

    def test_pharmacy_stock_sync_is_throttled(self):
        from pharmacy.services import sync_pharmacy_stock_notifications
        from django.core.cache import cache

        cache.clear()
        sync_pharmacy_stock_notifications()
        self.assertTrue(cache.get('pharmacy_stock_sync_throttle'))

        # Second call within 5 mins should exit immediately without queries
        with self.assertNumQueries(0):
            sync_pharmacy_stock_notifications()

    def test_admin_tests_runs_in_single_query(self):
        from lab.models import LabTestMaster
        from core.admin_api import admin_tests
        for i in range(10):
            LabTestMaster.objects.create(name=f'Speed Test {i}', rate=100)

        factory = RequestFactory()
        request = factory.get('/admin/hms-tests/')
        request.user = self.admin_user

        # View function itself must execute in exactly 1 query (no N+1 per test row)
        with self.assertNumQueries(1):
            response = admin_tests(request)
            self.assertEqual(response.status_code, 200)


class MedicalAssistantAPITests(TestCase):
    def setUp(self):
        self.patient = Patient.objects.create(name='Test Patient', mobile='5550100')
        self.client = APIClient()
        self.doctor = User.objects.create_user(username='doctor', password='test-password')
        self.doctor.groups.add(Group.objects.get_or_create(name='Doctor')[0])

    def test_receptionist_cannot_access_patient_context(self):
        receptionist = User.objects.create_user(username='frontdesk', password='test-password')
        receptionist.groups.add(Group.objects.get_or_create(name='Receptionist')[0])
        self.client.force_login(receptionist)
        response = self.client.post(reverse('core:medical_assistant_context'), {'uhid': self.patient.uhid}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_doctor_can_select_patient(self):
        self.client.force_login(self.doctor)
        response = self.client.post(reverse('core:medical_assistant_context'), {'uhid': self.patient.uhid}, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['patient']['uhid'], self.patient.uhid)

    @patch('core.medical_assistant.chatbot_views.run', return_value='Possible considerations are for clinician review.')
    def test_chat_audits_digest_without_saving_clinical_text(self, _run):
        self.client.force_login(self.doctor)
        response = self.client.post(reverse('core:medical_assistant_chat'), {
            'uhid': self.patient.uhid,
            'message': 'Summarize this patient history',
        }, format='json')
        self.assertEqual(response.status_code, 200)
        audit = MedicalAssistantAudit.objects.get(pk=response.json()['audit_id'])
        self.assertNotIn('Summarize', audit.question_digest)
        self.assertEqual(audit.outcome, 'success')

    def test_chat_requires_patient_selection(self):
        self.client.force_login(self.doctor)
        response = self.client.post(reverse('core:medical_assistant_chat'), {'message': 'hello'}, format='json')
        self.assertEqual(response.status_code, 400)

    def test_unauthenticated_api_returns_json_401(self):
        response = self.client.post(reverse('core:medical_assistant_context'), {'uhid': self.patient.uhid}, format='json')
        self.assertEqual(response.status_code, 401)
