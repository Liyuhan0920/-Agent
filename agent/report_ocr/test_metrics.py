import unittest
from .metrics import metrics_from_lines


def parse(text):
    return metrics_from_lines([{'text': text, 'page': 1, 'confidence': .95}])


class PrintedRangeTests(unittest.TestCase):
    def test_joined_platelet_unit(self):
        m = parse('血小板23010^9/L 125-350')[0]
        self.assertEqual((m['value'], m['unit'], m['flag']), ('230', '10^9/L', 'IN_RANGE'))

    def test_joined_decimal_exponent(self):
        m = parse('红细胞4.510^12/L 4.0-5.5')[0]
        self.assertEqual((m['value'], m['unit']), ('4.5', '10^12/L'))

    def test_spaced_scientific(self):
        self.assertEqual(parse('白细胞 12.3 10^9/L 3.5-9.5')[0]['flag'], 'HIGH')

    def test_plain_unit(self):
        self.assertEqual(parse('血红蛋白145g/L 130-175')[0]['value'], '145')

    def test_decimal_unit(self):
        self.assertEqual(parse('葡萄糖 5.2 mmol/L 3.9-6.1')[0]['flag'], 'IN_RANGE')

    def test_qualified_value(self):
        self.assertEqual(parse('检测项 <2 mg/L 1-4')[0]['flag'], 'UNVERIFIED')

    def test_no_range(self):
        self.assertEqual(parse('白细胞12.3 10^9/L'), [])

    def test_inverted_range(self):
        self.assertEqual(parse('检测项 2 mg/L 4-1'), [])

    def test_dangling_exponent(self):
        self.assertEqual(parse('血小板230^9/L 125-350'), [])

    def test_low(self):
        self.assertEqual(parse('血红蛋白 100 g/L 130-175')[0]['flag'], 'LOW')

    def test_dates_and_identifiers_are_not_numeric_metrics(self):
        for text in ['检查日期2026-11-27', '采样时间：2026/11/27', '出生日期1990-01-01',
                     '日期 2026年11月27日', '报告号2026-11-27', '页码 1-4', '编号1234-56-78']:
            with self.subTest(text=text):
                self.assertEqual(parse(text), [])


if __name__ == '__main__':
    unittest.main()
