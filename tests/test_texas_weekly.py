"""Integration test with agent-master-researcher checkout on PYTHONPATH."""
import asyncio
import sqlite3
import tempfile
import unittest
from pathlib import Path

try:
    from scripts.texas_weekly import run
except ModuleNotFoundError as exc:
    if exc.name != 'data_factory':
        raise
    run = None


def retailer(i, **kwargs):
    url = f'https://shop{i}.example'
    return dict(dict(source=url, company=f'Shop {i}', status='Open', state='TX', stores=2,
                     category='furniture', independent=True, suppressed=False, client=False,
                     ownership_url=url, stores_url=url, signals={'seo':url},
                     findings={'seo':'missing local page'}), **kwargs)


@unittest.skipUnless(run, 'requires Data Factory checkout')
class Texas(unittest.TestCase):
    def test_top(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = str(Path(tmp)/'factory.db')
            def check(rows):
                return asyncio.run(run(dict(candidates=rows, history=[retailer(0)]),
                                       str(Path(tmp)/'state.db'), db))
            self.assertEqual(check([retailer(0), retailer(1,state='OK'), retailer(2,client=True),
                                    retailer(3,status='Closed'), retailer(4,suppressed=True),
                                    retailer(5,stores=26), retailer(6,signals={}),
                                    retailer(7,parent='Shop 0'), retailer(8,independent=False)]), [])
            self.assertEqual(len(check([retailer(1),retailer(2,parent='Shop 1'),
                                        retailer(3,source='https://www.shop1.example')])),1)
            rows = check([retailer(i) for i in range(31)] +
                         [retailer(99, person='Test',role='Owner',verified=True,
                                   evidence='https://shop99.example')])
            self.assertEqual(len(rows),25)
            self.assertEqual((rows[0]['company'],rows[0]['score']),('Shop 99',45))
            self.assertEqual(rows[-1]['rank'],25)
            conn = sqlite3.connect(db)
            self.addCleanup(conn.close)
            for row in rows:
                self.assertTrue(conn.execute('SELECT 1 FROM evidence WHERE id=?',
                                (row['factory']['referenceId'],)).fetchone())
