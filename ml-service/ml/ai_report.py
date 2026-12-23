from ml.ollama_client import ask_ollama_json
from ml.text_utils import compact_text, extract_json_from_text, normalize_text
import re


SECTION_RULES = {
    "introduction": {
        "title": "Введение",
        "signals": ["введение", "цель работы", "задачи работы", "актуальность"],
    },
    "theory": {
        "title": "Теоретическая часть",
        "signals": ["теоретическая часть", "теория", "теоретические сведения", "основные понятия"],
    },
    "practice": {
        "title": "Практическая часть",
        "signals": ["практическая часть", "ход работы", "выполнение работы", "эксперимент", "результаты измерений"],
    },
    "conclusion": {
        "title": "Заключение",
        "signals": ["заключение", "вывод", "выводы", "в результате работы"],
    },
    "references": {
        "title": "Список литературы",
        "signals": ["список использованных источников", "список литературы", "литература", "источники", "библиографический список"],
    },
}


def analyze_report_structure(document_text: str) -> tuple[dict, bool]:
    try:
        return analyze_report_structure_ollama(document_text), True
    except Exception as error:
        print(f"[AI FALLBACK] report structure: {error}")
        return analyze_report_structure_fallback(document_text), False


def analyze_report_structure_ollama(document_text: str) -> dict:
    text = document_text.strip()
    if len(text) > 5000:
        text = text[:3000] + '\n…\n' + text[-1900:]
    prompt = f"""
Проанализируй структуру русскоязычного учебного отчёта.

Определи, какие смысловые разделы присутствуют, а каких не хватает.

Используй только технические ключи:
- introduction
- theory
- practice
- conclusion
- references

Не добавляй другие ключи разделов.

Верни строго JSON:
{{
  "found_sections": ["introduction"],
  "missing_sections": ["theory"],
  "has_required_structure": false
}}

Текст отчёта:
{compact_text(text, 5000)}
"""

    data = extract_json_from_text(ask_ollama_json(prompt))
    if not isinstance(data, dict) or not isinstance(data.get('found_sections'), list):
        raise ValueError('Некорректный ответ модели')
    detected = data['found_sections']
    if any(not isinstance(key, str) or key not in SECTION_RULES for key in detected):
        raise ValueError('Неизвестный раздел')
    # Never translate machine identifiers. Explicit headings take priority even
    # when the LLM only sees the beginning and the end of a long document.
    headings = {normalize_text(re.sub(r'^\s*[0-9.]+\s*', '', line)) for line in document_text.splitlines()}
    found = [key for key, rule in SECTION_RULES.items()
             if key in detected or headings.intersection(rule['signals'])]
    missing = [key for key in SECTION_RULES if key not in found]

    return {
        "found_sections": found,
        "missing_sections": missing,
        "has_required_structure": len(missing) == 0,
    }


def analyze_report_structure_fallback(document_text: str) -> dict:
    text = normalize_text(document_text)

    found = []
    missing = []

    for key, data in SECTION_RULES.items():
        if any(' ' + signal + ' ' in ' ' + text + ' ' for signal in data["signals"]):
            found.append(key)
        else:
            missing.append(key)

    return {
        "found_sections": found,
        "missing_sections": missing,
        "has_required_structure": len(missing) == 0,
    }


def get_section_title(section_key: str) -> str:
    return SECTION_RULES.get(section_key, {}).get("title", section_key)
