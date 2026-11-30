"""Conservative printed-range extraction; does not infer a diagnosis."""
import re

NAME = r'([\u4e00-\u9fffA-Za-z][\u4e00-\u9fffA-Za-z ()（）*\-]{0,40}?)\s*'
VALUE = r'([<>≤≥]?\s*-?\d+(?:\.\d+)?)'
# Match the full scientific unit before the generic numeric fallback. OCR can
# remove the space in "230 10^9/L"; a greedy generic value reads 23010.
SCIENTIFIC = re.compile(NAME + VALUE + r'\s*((?:[x×]\s*)?10\s*(?:\^|\*\*)\s*\d+\s*/\s*(?:mL|uL|μL|µL|L))\s*$', re.I)
GENERIC = re.compile(NAME + VALUE + r'(.*)$')


def metrics_from_lines(lines):
    metrics = []
    for line in lines:
        text = line['text'].strip()
        # A date such as 检查日期2026-11-27 is metadata, not value 2026
        # with the negative reference interval -11 to 27.
        if re.search(r'(?:日期|时间|出生|年龄|编号|样本号|条码|报告号|页码)\s*[:：]?\s*\d', text):
            continue
        if re.search(r'\d{4}\s*[-/.年]\s*\d{1,2}\s*[-/.月]\s*\d{1,2}\s*日?\s*$', text):
            continue
        match = re.search(r'(-?\d+(?:\.\d+)?)\s*[-~～—至]\s*(-?\d+(?:\.\d+)?)\s*$', text)
        if not match:
            continue
        head = text[:match.start()].strip()
        value_match = SCIENTIFIC.match(head) or GENERIC.match(head)
        if not value_match:
            continue
        name, value, unit = value_match.groups()
        # A dangling exponent is ambiguous, never classify it as abnormal.
        if re.match(r'\s*(?:\^|\*\*)', unit):
            continue
        low, high = float(match[1]), float(match[2])
        if low > high:
            continue
        qualified = any(c in value for c in '<>≤≥')
        numeric = float(value.replace(' ', '')) if not qualified else None
        flag = 'UNVERIFIED' if qualified else 'HIGH' if numeric > high else 'LOW' if numeric < low else 'IN_RANGE'
        metrics.append({'name': name.strip(), 'value': value.strip(), 'unit': unit.strip(),
                        'reference': match[0], 'flag': flag, 'page': line['page'],
                        'source': text, 'confidence': line['confidence']})
    return metrics[:100]
