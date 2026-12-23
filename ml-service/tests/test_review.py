import json

import ml.review as reviewer


def test_reject_unsafe_corrections():
    paragraphs = [dict(text='Замер не подтвердил 42 мс. Это потверждает результат.', editable=e)
                  for e in (False, True)]
    suggestions = [reviewer.Correction(index=1, original=a, replacement=b)
                   for a, b in [('42', '55'), ('не', ''), ('результат', 'результаты'), ('мс', 'км')]]
    assert list(reviewer.spelling_edits(paragraphs, suggestions)) == [
        dict(index=1, text='Замер не подтвердил 42 мс. Это подтверждает результат.',
             reason='«потверждает» → «подтверждает»')]


def test_nested_section_text():
    wrapped = json.dumps(dict(editable=True, text='Draft text'))
    assert reviewer.section_text(wrapped) == 'Draft text'
    assert reviewer.section_text('{"editable": true') == ''
    assert reviewer.section_text('Plain text') == 'Plain text'


def test_grounded_conclusion(monkeypatch):
    monkeypatch.setattr(reviewer, 'ask_ollama_json', lambda *args, **kw: json.dumps(
        dict(result_index=99, check_indices=[], corrections=[])))
    fact = 'Среднее время отклика составило 42 мс.'
    data = reviewer.ReviewInput(topic='Отклик', missing=['Заключение'],
                                paragraphs=[dict(text=fact, editable=True)])
    result = reviewer.review(data)
    assert result['sections'] == [dict(title='Заключение', text=fact)]
    assert result['advice'] == []
    data.paragraphs[0].text = 'Цель работы — измерить отклик.'
    assert not reviewer.review(data)['sections']


def test_conflicting_measurements():
    lines = ['Сопротивление составило 6 Ом.', 'Сопротивление составило 9 Ом.']
    fact, advice = reviewer.findings(lines, 1, [])
    assert not fact and all(line in advice[0] for line in lines)


def test_missing_units_and_overclaim():
    lines = ['Высота выросла с 8 до 10.', 'Полив всегда ускоряет рост.']
    fact, advice = reviewer.findings(lines, 1, [])
    assert not fact and len(advice) == 2
    assert 'единицу' in advice[0] and 'всегда' in advice[1]
