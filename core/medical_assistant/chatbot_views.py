import hashlib
import json
import logging

from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django.conf import settings

from core.rbac import ADMIN, DOCTOR
from core.models import MedicalAssistantAudit
from .ollama_service import OllamaUnavailable
from .patient_context import get_patient, patient_records
from .rag_pipeline import run

logger = logging.getLogger(__name__)


def _authorized(request):
    if not request.user.is_authenticated:
        return False
    if request.user.is_superuser:
        return True
    return request.user.groups.filter(name__in=(ADMIN, DOCTOR)).exists()


def _body(request):
    try:
        data = json.loads(request.body or b'{}')
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


@require_POST
def patient_context(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Sign in to use the medical assistant.'}, status=401)
    if not settings.MEDICAL_ASSISTANT_ENABLED:
        return JsonResponse({'error': 'The medical assistant is disabled on this deployment.'}, status=503)
    if not _authorized(request):
        return JsonResponse({'error': 'This assistant is available to Doctors and Admins only.'}, status=403)
    data = _body(request)
    uhid = str((data or {}).get('uhid', '')).strip()[:20]
    if not uhid:
        return JsonResponse({'error': 'Enter a patient UHID.'}, status=400)
    patient = get_patient(uhid)
    if not patient:
        return JsonResponse({'error': 'Patient not found.'}, status=404)
    records = patient_records(patient)
    return JsonResponse({'patient': {'uhid': patient.uhid, 'name': patient.name}, 'sources': [meta['source'] for _, meta in records]})


@require_POST
def chat_message(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Sign in to use the medical assistant.'}, status=401)
    if not settings.MEDICAL_ASSISTANT_ENABLED:
        return JsonResponse({'error': 'The medical assistant is disabled on this deployment.'}, status=503)
    if not _authorized(request):
        return JsonResponse({'error': 'This assistant is available to Doctors and Admins only.'}, status=403)
    data = _body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid request body.'}, status=400)
    question = str(data.get('message', '')).strip()
    uhid = str(data.get('uhid', '')).strip()[:20]
    if not question or len(question) > 2000:
        return JsonResponse({'error': 'Enter a question of up to 2,000 characters.'}, status=400)
    if not uhid:
        return JsonResponse({'error': 'Select a patient by UHID before asking a patient-specific question.'}, status=400)
    patient = get_patient(uhid)
    if not patient:
        return JsonResponse({'error': 'Patient not found.'}, status=404)
    history = data.get('history', [])
    if not isinstance(history, list):
        return JsonResponse({'error': 'Conversation history must be a list.'}, status=400)
    history = [
        {'role': item['role'], 'content': str(item['content'])[:2000]}
        for item in history[-8:]
        if isinstance(item, dict) and item.get('role') in ('user', 'assistant') and isinstance(item.get('content'), str)
    ]
    digest = hashlib.sha256(question.encode('utf-8')).hexdigest()
    audit = MedicalAssistantAudit.objects.create(user=request.user, patient=patient, question_digest=digest, outcome='pending')
    try:
        response = run(question, patient_records(patient), patient.pk, history)
        if not response:
            raise OllamaUnavailable('The local model returned an empty response.')
    except OllamaUnavailable:
        audit.outcome = 'unavailable'
        audit.save(update_fields=['outcome'])
        return JsonResponse({'error': 'Local Ollama is unavailable. Check that Ollama and the configured model are running.'}, status=503)
    except Exception:
        logger.exception('Medical assistant request failed; audit id=%s', audit.pk)
        audit.outcome = 'error'
        audit.save(update_fields=['outcome'])
        return JsonResponse({'error': 'Assistant request failed. Check the local Ollama service and server logs.'}, status=503)
    audit.outcome = 'success'
    audit.save(update_fields=['outcome'])
    return JsonResponse({'response': response, 'patient': {'uhid': patient.uhid, 'name': patient.name}, 'audit_id': audit.pk})


@require_POST
def summarize_patient(request):
    if not request.user.is_authenticated:
        return JsonResponse({'error': 'Sign in to use the medical assistant.'}, status=401)
    data = _body(request)
    if data is None:
        return JsonResponse({'error': 'Invalid request body.'}, status=400)
    data['message'] = 'Prepare a concise clinical summary of this patient based only on the retrieved records.'
    request._body = json.dumps(data).encode('utf-8')
    return chat_message(request)
