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
        home = self.client.get('/')
        self.assertEqual(home.status_code, 200)
        self.assertEqual(home.headers['cache-control'], 'no-cache')
        self.assertNotIn('__DEMO_ASSET_VERSION__', home.text)
        for asset in ['demo.css', 'demo.js']:
            url = re.search(r'/assets/' + re.escape(asset) + r'\?v=[a-f0-9]{12}', home.text).group()
            self.assertEqual(self.client.get(url).content, (Path(__file__).parent / 'static' / asset).read_bytes())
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

    def test_analysis_presets_totals_and_mixed_exam_rank(self):
        catalog = self.client.get('/api/demo/analysis/catalog').json()
        self.assertEqual(len(catalog['students']), 120)
        self.assertEqual([preset['key'] for preset in catalog['presets']], ['totals', 'types', 'profiles'])
        from demo.analysis import available_metrics
        self.assertTrue({'total3','total9'} <= available_metrics(catalog['exams'][:2]))
        self.assertTrue({'total3','total4','total6'} <= available_metrics(catalog['exams'][2:4]))
        mixed = available_metrics(catalog['exams'])
        self.assertEqual(mixed, {'chinese','math','english','total3','overall_rank'})
        for preset in catalog['presets']:
            response = self.client.post('/api/demo/analysis/chart', json={key:preset[key] for key in ['students','exams','metric','statistic','chart']})
            self.assertEqual(response.status_code, 200, response.text)
            self.assertEqual(len(response.json()['series']), 3)
            if preset['chart'] == 'radar':
                self.assertEqual(len(response.json()['labels']), 6)
        response = self.client.post('/api/demo/analysis/chart', json={'students':[1,2,3,4,5], 'exams':[5,4,3,2,1], 'metric':'overall_rank', 'statistic':'grade_rank'})
        data = response.json()
        self.assertEqual(len(data['series']), 5)
        self.assertEqual([exam['id'] for exam in data['exams']], [1,2,3,4,5])
        for series in data['series']:
            self.assertIsNone(series['points'][-1]['value'])
            for index, point in enumerate(series['points'][:-1], 1):
                source = next(row for row in self.app.state.samples['details'][(index,'calculated')]['rows'] if row['id']==series['id'])
                self.assertEqual(point['value'], source[f'{"total9" if index<=2 else "total6"}:grade_rank'])
        for options in [
            {'students':[1], 'exams':[1,3], 'metric':'total6'},
            {'students':[1], 'exams':[1,3], 'metric':'overall_rank', 'statistic':'score'},
            {'students':[999], 'exams':[1], 'metric':'total3'},
        ]:
            self.assertEqual(self.client.post('/api/demo/analysis/chart', json=options).status_code, 400)
        self.assertEqual(self.client.post('/api/demo/analysis/chart', json={'students':[1,2,3,4,5,6], 'exams':[1]}).status_code, 422)

    def test_radar_uses_valid_exam_counts_and_subject_populations(self):
        # Student 77 misses English on exam 4; the mean must use exam 3 only.
        response = self.client.post('/api/demo/analysis/chart', json={'students':[77], 'exams':[3,4], 'chart':'radar'})
        data = response.json()
        english = next(index for index, subject in enumerate(data['subjects']) if subject['key']=='english')
        self.assertEqual(data['series'][0]['counts'][english], 1)
        source = next(row for row in self.app.state.samples['details'][(3,'calculated')]['rows'] if row['id']==77)
        self.assertEqual(data['series'][0]['values'][english], round(source['english:original_score']/150*100,2))
        rows = self.app.state.samples['details'][(3,'calculated')]['rows']
        selected = next(row for row in rows if row['biology:grade_rank'] is not None)
        population = sum(row['biology:grade_rank'] is not None for row in rows)
        self.assertLess(population, 120)
        data = self.client.post('/api/demo/analysis/chart', json={'students':[selected['id']], 'exams':[3], 'chart':'radar', 'statistic':'grade_rank'}).json()
        biology = next(index for index, subject in enumerate(data['subjects']) if subject['key']=='biology')
        series = data['series'][0]
        self.assertEqual(series['values'][biology], round((population-selected['biology:grade_rank'])/population*100,2))
        self.assertEqual(series['evidence'][biology][0]['population'], population)

    def test_exam_samples_preserve_identity_and_infer_only_when_supported(self):
        meta = self.client.get('/api/demo/samples').json()
        self.assertEqual(len(meta['exams']), 5)
        before, after = meta['identity_example']
        self.assertEqual(before['person_id'], after['person_id'])
        self.assertEqual(before['name'], after['name'])
        self.assertNotEqual(before['number'], after['number'])
        self.assertNotEqual(before['class_id'], after['class_id'])
        for exam_id, expected_total in [(1,'total9'), (2,'total9'), (3,'total6'), (4,'total6'), (5,'total3')]:
            sample = self.client.get(f'/api/demo/samples/{exam_id}').json()
            self.assertEqual(len(sample['rows']), 120)
            row = next(row for row in sample['rows'] if row['name'] == before['name'])
            self.assertEqual(row['id'], before['person_id'])
            self.assertIn(f'{expected_total}:total_score', row)
        placement = self.client.get('/api/demo/samples/3?stage=recognized').json()
        self.assertEqual(placement['processing']['matched'], 120)
        self.assertEqual(placement['processing']['changed_numbers'], 120)
        self.assertGreater(placement['processing']['changed_classes'], 0)
        inferred = self.client.get('/api/demo/samples/4').json()
        self.assertEqual(inferred['processing']['inferred'], 119)
        self.assertEqual(inferred['processing']['needs_review'], 1)
        unresolved = [row for row in inferred['rows'] if row['_needs_review']]
        self.assertEqual(len(unresolved), 1)
        self.assertEqual(unresolved[0]['combo_source'], 'Needs review')
        self.assertIsNone(unresolved[0]['total6:total_score'])
        for exam_id in [1, 2, 5]:
            sample = self.client.get(f'/api/demo/samples/{exam_id}').json()
            self.assertFalse(sample['processing']['selected'])
            self.assertEqual(sample['processing']['inferred'], 0)
            self.assertFalse(any('normalized_score' in column.get('field','') for group in sample['columns'] for column in group.get('columns',[])))

    def test_sample_processing_replay_matches_workbook_and_computed_values(self):
        imported = self.client.get('/api/demo/samples/4?stage=imported').json()
        recognized = self.client.get('/api/demo/samples/4?stage=recognized').json()
        calculated = self.client.get('/api/demo/samples/4?stage=calculated').json()
        self.assertNotIn('Subject combination', imported['processing']['source_columns'])
        self.assertNotIn('subject_combination', [column.get('field') for column in imported['columns']])
        self.assertFalse(any(row['_needs_review'] for row in imported['rows']))
        for stage in [imported, recognized]:
            self.assertFalse(any('normalized_score' in column.get('field','') for group in stage['columns'] for column in group.get('columns',[])))
        from reports.data_analysis import calculate_normalized_score_from_percentage
        for row in calculated['rows']:
            for subject, conversion in row['_conversion'].items():
                self.assertEqual(conversion['raw'], row[f'{subject}:original_score'])
                self.assertEqual(conversion['converted'], calculate_normalized_score_from_percentage(conversion['percentile'] / 100))
                self.assertEqual(conversion['converted'], row[f'{subject}:normalized_score'])
        source = self.client.get('/api/demo/samples/4/source')
        self.assertEqual(source.status_code, 200)
        source_book = load_workbook(BytesIO(source.content), data_only=True)
        self.assertEqual(source_book.active.max_row, 121)
        self.assertEqual([cell.value for cell in source_book.active[1]], imported['processing']['source_columns'])
        for exam_id in [1, 4, 5]:
            response = self.client.get(f'/api/demo/samples/{exam_id}/report')
            self.assertEqual(response.status_code, 200)
            workbook = load_workbook(BytesIO(response.content), data_only=True)
            self.assertEqual(workbook.sheetnames, ['Results','Guide'])
            self.assertEqual(workbook['Results'].max_row, 121)
            self.assertFalse(any(re.search('[\u4e00-\u9fff]', str(cell.value)) for sheet in workbook for row in sheet for cell in row if cell.value))
        from demo.samples import build_samples
        database = self.root / 'data/cohorts/demo-v2.sqlite'
        before = hashlib.sha256(database.read_bytes()).digest()
        rebuilt = build_samples()
        self.assertEqual(before, hashlib.sha256(database.read_bytes()).digest())
        self.assertEqual(rebuilt, self.app.state.samples)


if __name__ == '__main__':
    unittest.main()
