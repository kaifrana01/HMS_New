import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings


class OllamaUnavailable(RuntimeError):
    pass


def generate(messages, *, model=None):
    """Call only the configured Ollama host; this does not use a cloud LLM."""
    base = getattr(settings, 'OLLAMA_BASE_URL', 'http://127.0.0.1:11434').rstrip('/')
    payload = json.dumps({
        'model': model or getattr(settings, 'OLLAMA_MODEL', 'qwen2.5:3b'),
        'messages': messages,
        'stream': False,
        'options': {'temperature': 0.2},
    }).encode()
    request = Request(base + '/api/chat', data=payload, headers={'Content-Type': 'application/json'})
    try:
        with urlopen(request, timeout=getattr(settings, 'OLLAMA_TIMEOUT', 90)) as response:
            data = json.loads(response.read().decode())
        return data.get('message', {}).get('content', '').strip()
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        raise OllamaUnavailable('The configured local Ollama service is unavailable.') from exc
