"""Run in its own process: python -m unittest demo.test_demo."""
import hashlib
import json
import os
import re
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import load_workbook


class DemoIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name) / 'open312-demo'
        cls.previous = {key: os.environ.get(key) for key in ['OPEN312_DEMO_DATA_DIR', 'OPEN312_DATA_DIR']}
        os.environ['OPEN312_DEMO_DATA_DIR'] = str(cls.root)
        os.environ['OPEN312_DATA_DIR'] = '/must-not-use-existing-data'
        import demo_app
        cls.client = TestClient(demo_app.app)
        cls.client.__enter__()
        cls.app = demo_app.app

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        for key, value in cls.previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        cls.temporary.cleanup()

    def test_guest_access_and_production_routes_absent(self):
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertEqual(self.client.get('/health').json()['environment'], 'demo')
        self.assertFalse((self.root / 'data/users.sqlite').exists())
        self.assertTrue((self.root / 'data/cohorts/demo-v1.sqlite').exists())
        for method, path in [('GET','/login'), ('GET','/admin'), ('GET','/docs'), ('GET','/data/users.sqlite'), ('GET','/open312/'), ('POST','/api/auth/login'), ('POST','/api/exams/upload'), ('DELETE','/api/exams/1'), ('POST','/api/exams/edit_exam_data/1')]:
            with self.subTest(path=path):
                self.assertEqual(self.client.request(method, path).status_code, 404)
        self.assertEqual(self.client.get('/api/demo/exams/999').status_code, 404)
        self.assertEqual(self.client.get('/api/demo/trends?students=999').status_code, 400)
        self.assertEqual(self.client.post('/api/demo/report', json={'exam_id':1, 'cohort_id':'production'}).status_code, 422)

    def test_seed_scores_ranks_and_missing_values(self):
        meta = self.client.get('/api/demo/catalog').json()
        self.assertEqual(''.join(subject['code'] for subject in meta['subjects']), 'CMEFKBHPG')
        self.assertEqual(len(meta['students']), 120)
        self.assertEqual(len({student['name'] for student in meta['students']}), 120)
        for exam in meta['exams']:
            for mode in ['raw', 'converted']:
                data = self.client.get(f'/api/demo/exams/{exam["id"]}?mode={mode}').json()
                self.assertEqual(len(data['rows']), 120)
                for row in data['rows']:
                    selected = [subject for subject in meta['subjects'] if subject['code'] in 'CME' + row['combination']]
                    self.assertEqual(len(selected), 6)
                    values = [row['scores'][subject['key']] for subject in selected]
                    if any(value is None for value in values):
                        self.assertIsNone(row['total'])
                        self.assertIsNone(row['rank'])
                    else:
                        self.assertAlmostEqual(row['total'], sum(values), places=1)
                        self.assertTrue(1 <= row['rank'] <= 60)
                        self.assertTrue(1 <= row['class_rank'] <= 30)
                    for subject in selected:
                        value = row['scores'][subject['key']]
                        if value is not None:
                            self.assertTrue(0 <= value <= subject['maximum'])
                    self.assertTrue(row['combination'].startswith('F' if row['track'] == 'Physics' else 'H'))
        trend = self.client.get('/api/demo/trends?students=1&mode=converted').json()['series'][0]['values']
        self.assertIsNone(trend[1])
        self.assertLess(trend[0], trend[2])
        self.assertLess(trend[2], trend[3])
        converted = self.client.get('/api/demo/exams/4?mode=converted').json()['rows'][0]
        raw = self.client.get('/api/demo/exams/4?mode=raw').json()['rows'][0]
        self.assertNotEqual(converted['total'], raw['total'])
        self.assertEqual(converted['scores']['math'], raw['scores']['math'])

    def test_english_reports_are_consistent_and_concurrent(self):
        def download(mode):
            response = self.client.post('/api/demo/report', json={'exam_id':4, 'mode':mode})
            self.assertEqual(response.status_code, 200)
            workbook = load_workbook(BytesIO(response.content), data_only=True)
            self.assertEqual(workbook.sheetnames, ['Results', 'Class summary', 'Score trends', 'Guide'])
            self.assertEqual(workbook['Results'].max_row, 121)
            self.assertEqual(workbook['Results'].cell(2,15).value, self.client.get(f'/api/demo/exams/4?mode={mode}').json()['rows'][0]['total'])
            self.assertFalse(any(re.search('[\u4e00-\u9fff]', str(cell.value)) for sheet in workbook for row in sheet for cell in row if cell.value is not None))
            return workbook['Results'].cell(2,15).value
        before = json.dumps(self.app.state.catalog['exams'][(4,'converted')], sort_keys=True)
        with ThreadPoolExecutor(max_workers=3) as pool:
            values = list(pool.map(download, ['raw','converted','raw']))
        self.assertEqual(values[0], values[2])
        self.assertNotEqual(values[0], values[1])
        self.assertEqual(before, json.dumps(self.app.state.catalog['exams'][(4,'converted')], sort_keys=True))
        minimal = self.client.post('/api/demo/report', json={'exam_id':1, 'include_summary':False, 'include_trends':False})
        self.assertEqual(load_workbook(BytesIO(minimal.content)).sheetnames, ['Results','Guide'])

    def test_restart_is_idempotent_and_read_only(self):
        from demo.data import build_catalog
        database = self.root / 'data/cohorts/demo-v1.sqlite'
        before = hashlib.sha256(database.read_bytes()).digest()
        rebuilt = build_catalog()
        self.assertEqual(before, hashlib.sha256(database.read_bytes()).digest())
        self.assertEqual(self.app.state.catalog, rebuilt)


if __name__ == '__main__':
    unittest.main()
