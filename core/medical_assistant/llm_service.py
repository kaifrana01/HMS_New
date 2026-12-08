from .ollama_service import generate


def answer(question, context, history=()):
    system = (
        'You are ShantiVeer AI Medical Assistant supporting a licensed clinician. '
        'This is decision support, never a diagnosis or prescription. Do not invent facts. '
        'Use only the supplied patient context; say when information is missing. '
        'Clearly distinguish recorded diagnoses from possible considerations. Never recommend '
        'a medication or dose. For emergencies advise immediate clinician assessment. '
        'Cite the exact source labels included in context. Structure your answer with headings: '
        'Patient Context, Clinical Findings, Abnormal Results, Possible Conditions, Risk Indicators, '
        'Recommended Next Steps, Sources. Mark sections unavailable when evidence is absent.'
    )
    messages = [
        {'role': 'system', 'content': system},
        {'role': 'system', 'content': f'RETRIEVED RECORDS FOR THIS REQUEST ONLY:\n{context}'},
    ]
    messages.extend(history)
    messages.append({'role': 'user', 'content': question})
    return generate(messages)
