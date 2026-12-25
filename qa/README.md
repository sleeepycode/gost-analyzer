# Системное тестирование

[Тест-кейсы](CASES.md) · [Итоговый отчёт](REPORT.md) · [Реестр результатов](results.csv)

Запуск из корня репозитория в PowerShell 7. Нужны Docker Desktop, Python 3.11+, Chrome и свободный порт 13030. В корневом `.env` укажите `DOC_FONTS_DIR` с файлами Times New Roman, Arial и Calibri. На порту 11434 хоста должна отвечать Ollama с установленной `qwen2.5:3b`. Повторного скачивания нет. Для реального запроса к модели используются синтетические данные.

## Подготовка

```powershell
python -m venv "$env:TEMP/gost-qa-venv"
& "$env:TEMP/gost-qa-venv/Scripts/Activate.ps1"
python -m pip install -r qa/requirements.txt
pwsh -NoProfile -File qa/start.ps1
```

Сценарий собирает образы, поднимает временный PostgreSQL, проверяет миграции до ревизии 0009, запускает остальные сервисы и ждёт готовности API. Если схема изменилась, проверьте актуальность целевой ревизии отката. Рабочие учётные записи не нужны. Не запускайте несколько копий одновременно.

## Запуск

```powershell
pwsh -NoProfile -File qa/unit.ps1
python -B -m pytest -p no:cacheprovider -q qa/test_auth.py qa/test_integrations.py qa/test_browser.py qa/test_system.py --tb=short --junitxml="$env:TEMP/gost-qa-results.xml"
python -B -m pytest -p no:cacheprovider -q qa/test_recovery.py --tb=short --junitxml="$env:TEMP/gost-qa-recovery.xml"
```

Каждая команда возвращает ненулевой код при сбое. Первый сценарий печатает каталог с тремя XML-файлами. Для ML он устанавливает pytest во временный каталог. Контейнеры сервисных тестов работают без сети. Системные тесты используют настоящий HTTP, PostgreSQL и Chrome. Проверка недостающего PDF в UI-04 подменяет один ответ 404. Не запускайте тесты восстановления параллельно с другими тестами. Они останавливают и запускают только два контейнера проекта `gost-qa`.

## Сверка результатов

В текущей версии есть открытые дефекты. Запускайте команды по отдельности, чтобы получить все протоколы даже при ненулевом коде выхода. Для обновления реестра укажите каталог, который вывела команда unit.ps1. Скрипт перезапишет qa/results.csv. В отчёте обновите итоги отдельно.

```powershell
$unit = Read-Host 'Каталог JUnit с тремя XML'
python qa/results.py $unit "$env:TEMP/gost-qa-results.xml" "$env:TEMP/gost-qa-recovery.xml"
Import-Csv qa/results.csv -Delimiter ';' | Group-Object Группа,Результат
```

Для точечного прогона правил доступа используйте [test_access_contract.py](../backend/tests/test_access_contract.py) из изолированного окружения Backend. Пять групп системных тестов используют одноразовые данные. В повторном прогоне UI-11 уже включён в test_browser.py и отдельный XML для него не требуется.

## Завершение

```powershell
pwsh -NoProfile -File qa/stop.ps1
```

После остановки временные учётные записи, отчёты и база исчезнут. XML останутся в каталоге временных файлов. Снимок [results.csv](results.csv) относится только к зафиксированному прогону. Не публикуйте необработанные логи с локальными путями и данными окружения.
