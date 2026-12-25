"""Combine JUnit results without copying hostnames, logs or credentials."""
import csv
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def rows(paths):
    for path in paths:
        for case in ET.parse(path).iter('testcase'):
            module = case.attrib['classname'].split('.')[-1]
            service = {'test_system': 'API', 'test_browser': 'Chrome',
                       'test_auth': 'Auth', 'test_integrations': 'Integration',
                       'test_recovery': 'Recovery'}.get(module, path.stem)
            name = re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m[1], 16)), case.attrib['name'])
            match = re.match(r'test_([a-z]+)(\d{2})(?:\[|$)', name)
            key = f'{match[1].upper()}-{match[2]}' if match else ''
            if module == 'test_access_contract':
                key = {'test_private_route_contract': 'POLICY-01',
                       'test_private_files_not_publicly_mounted': 'POLICY-02',
                       'test_session_lifetime': 'POLICY-03',
                       'test_password_storage': 'POLICY-04'}[name.split('[')[0]]
            status = next((tag.upper() for tag in ('error', 'failure', 'skipped')
                           if case.find(tag) is not None), 'PASS')
            yield [service, key, module, name, status, round(float(case.attrib['time'])*1000)]


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit('Usage: python qa/results.py UNIT_XML_DIR SYSTEM_XML RECOVERY_XML [OTHER_XML ...]')
    inputs = [Path(sys.argv[1]) / (name+'.xml') for name in ('backend', 'doc-service', 'ml-service')]
    data = list(rows(inputs + [Path(arg) for arg in sys.argv[2:]]))
    if len({tuple(row[:4]) for row in data}) != len(data):
        sys.exit('Overlapping JUnit suites: supply each test only once')
    with Path(__file__).with_suffix('.csv').open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter=';', lineterminator='\n')
        writer.writerow(['Группа', 'Кейс', 'Модуль', 'Тест', 'Результат', 'Время (мс)'])
        writer.writerows(data)
    print(len(data), 'tests')
