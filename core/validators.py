"""
Core security validators for ShantiVeer HMS.

Enforces strict file upload validation to prevent:
- Arbitrary File Upload (CWE-434)
- Stored Cross-Site Scripting via SVG/HTML uploads (CWE-79)
- Server-Side Execution / Malware distribution
- Denial of Service through oversized payloads
"""
import os
import re
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _

# Maximum file sizes
MAX_DOCUMENT_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024       # 5 MB

# Whitelists of allowed extensions (lowercase without leading dot)
ALLOWED_DOCUMENT_EXTENSIONS = {
    'pdf', 'jpg', 'jpeg', 'png', 'webp', 'doc', 'docx',
}

ALLOWED_IMAGE_EXTENSIONS = {
    'jpg', 'jpeg', 'png', 'webp',
}

# Blacklist of dangerous extensions (defense-in-depth)
DISALLOWED_EXTENSIONS = {
    'html', 'htm', 'svg', 'xml', 'shtml', 'xhtml',
    'php', 'phtml', 'php3', 'php4', 'php5', 'php7', 'phps',
    'py', 'pyc', 'pyo', 'pyd', 'js', 'jsp', 'asp', 'aspx', 'cgi', 'pl',
    'sh', 'bash', 'bat', 'cmd', 'ps1', 'vbs', 'vbe', 'wsf',
    'exe', 'dll', 'so', 'dylib', 'bin', 'msi', 'jar', 'com', 'scr',
}


def sanitize_filename(filename: str) -> str:
    """Sanitize uploaded filenames by removing path traversal characters
    and non-standard symbols while preserving standard basename and extension."""
    if not filename:
        return 'unnamed_file'
    basename = os.path.basename(str(filename).strip())
    # Remove null bytes and directory traversal characters
    cleaned = re.sub(r'[\x00/\\:\*\?"<>\|]', '', basename)
    # Remove leading dots to prevent hidden files
    cleaned = cleaned.lstrip('.')
    return cleaned or 'unnamed_file'


def validate_document_file(file_obj):
    """Validator for patient & staff documents (PDFs, images, Word docs).
    Rejects files exceeding size limits or matching disallowed/unrecognized extensions.
    """
    if not file_obj:
        return

    # Check file size
    file_size = getattr(file_obj, 'size', None)
    if file_size is not None and file_size > MAX_DOCUMENT_SIZE_BYTES:
        max_mb = MAX_DOCUMENT_SIZE_BYTES // (1024 * 1024)
        raise ValidationError(
            _(f'File size ({file_size / (1024 * 1024):.1f} MB) exceeds maximum allowed limit of {max_mb} MB.')
        )

    # Check file extension
    name = getattr(file_obj, 'name', '')
    ext = os.path.splitext(name)[1].lower().lstrip('.')

    if not ext:
        raise ValidationError(_('Uploaded file must have a valid file extension.'))

    if ext in DISALLOWED_EXTENSIONS:
        raise ValidationError(_(f'File type ".{ext}" is not permitted for security reasons.'))

    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        allowed_list = ', '.join(sorted(f'.{e}' for e in ALLOWED_DOCUMENT_EXTENSIONS))
        raise ValidationError(
            _(f'Unsupported file format ".{ext}". Allowed formats: {allowed_list}.')
        )


def validate_image_file(file_obj):
    """Validator for photo uploads (doctor photos, staff profile photos).
    Enforces strict image extensions (JPG, PNG, WEBP) and size limits.
    """
    if not file_obj:
        return

    # Check file size
    file_size = getattr(file_obj, 'size', None)
    if file_size is not None and file_size > MAX_IMAGE_SIZE_BYTES:
        max_mb = MAX_IMAGE_SIZE_BYTES // (1024 * 1024)
        raise ValidationError(
            _(f'Photo size ({file_size / (1024 * 1024):.1f} MB) exceeds maximum allowed limit of {max_mb} MB.')
        )

    # Check file extension
    name = getattr(file_obj, 'name', '')
    ext = os.path.splitext(name)[1].lower().lstrip('.')

    if not ext:
        raise ValidationError(_('Uploaded image must have a valid file extension.'))

    if ext in DISALLOWED_EXTENSIONS or ext not in ALLOWED_IMAGE_EXTENSIONS:
        allowed_list = ', '.join(sorted(f'.{e}' for e in ALLOWED_IMAGE_EXTENSIONS))
        raise ValidationError(
            _(f'Unsupported photo format ".{ext}". Allowed formats: {allowed_list}.')
        )
