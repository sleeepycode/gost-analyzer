"""Convert inline LaTeX to native Word equations."""
import re

from latex2mathml.converter import convert as to_mathml
from lxml import etree
from mathml2omml import convert as to_omml

MATH = 'http://schemas.openxmlformats.org/officeDocument/2006/math'


def equation(latex):
    if (not isinstance(latex, str) or not latex.strip() or len(latex) > 1000
            or re.search(r'\\(?:def|gdef|newcommand|renewcommand|href|include|input|html)', latex)):
        raise ValueError('Недопустимая формула LaTeX.')
    try:
        # The converter returns a prefixed fragment without a namespace declaration.
        fragment = to_omml(to_mathml(latex))
        root = etree.fromstring(
            f'<root xmlns:m="{MATH}">{fragment}</root>'.encode(),
            parser=etree.XMLParser(resolve_entities=False, no_network=True),
        )
        if len(root) != 1 or root[0].tag != f'{{{MATH}}}oMath':
            raise ValueError()
        return root[0]
    except Exception as exc:
        raise ValueError('Не удалось преобразовать формулу в Word. Проверьте выражение LaTeX.') from exc
