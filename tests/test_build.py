#!/usr/bin/env python3
"""Rollback-safety and durability regression tests for scripts/build_db.py.

Each test copies the repo (minus .git and the built DB) to a temp dir so the
real database is never touched. Run from the repo root:

    python3 -m unittest discover -s tests -v
"""
import csv, filecmp, os, shutil, sqlite3, subprocess, sys, tempfile, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def make_copy(dst):
    for d in ('data', 'db', 'raw', 'scripts'):
        shutil.copytree(os.path.join(ROOT, d), os.path.join(dst, d))

def run_build(dst):
    return subprocess.run([sys.executable, os.path.join(dst, 'scripts', 'build_db.py')],
                          capture_output=True, text=True, cwd=dst)

def db_hash(dst):
    import hashlib
    return hashlib.sha256(open(os.path.join(dst, 'data', 'wc26.sqlite'), 'rb').read()).hexdigest()

class BuildSafety(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='wc26test')
        make_copy(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_clean_build_and_counts(self):
        r = run_build(self.tmp)
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        db = sqlite3.connect(os.path.join(self.tmp, 'data', 'wc26.sqlite'))
        self.assertEqual(db.execute('SELECT COUNT(*) FROM matches').fetchone()[0], 104)
        self.assertEqual(db.execute('SELECT COUNT(*) FROM team_halves').fetchone()[0], 416)
        self.assertEqual(db.execute('SELECT COUNT(*) FROM weather_hourly').fetchone()[0], 15744)

    def test_verification_survives_rebuild(self):
        self.assertEqual(run_build(self.tmp).returncode, 0)
        r = run_build(self.tmp)  # second build must re-import the cross-check evidence
        self.assertEqual(r.returncode, 0, r.stderr + r.stdout)
        db = sqlite3.connect(os.path.join(self.tmp, 'data', 'wc26.sqlite'))
        self.assertEqual(db.execute('SELECT COUNT(*) FROM matches WHERE provisional=0').fetchone()[0], 98)
        xmap = {int(x['match_id']): x['result'] for x in csv.DictReader(open(os.path.join(self.tmp, 'data', 'fifa_crosscheck.csv')))}
        for mid, prov in db.execute('SELECT match_id, provisional FROM matches'):
            self.assertEqual(prov, 0 if xmap[mid] == 'score_match' else 1)

    def test_malformed_matches_csv_preserves_db(self):
        self.assertEqual(run_build(self.tmp).returncode, 0)
        before = db_hash(self.tmp)
        p = os.path.join(self.tmp, 'data', 'matches.csv')
        rows = open(p).read().splitlines()
        open(p, 'w').write('\n'.join(rows[:-5]))  # truncate to 99 matches
        r = run_build(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('BUILD REFUSED', r.stderr + r.stdout)
        self.assertEqual(db_hash(self.tmp), before)

    def test_missing_weather_file_preserves_db(self):
        self.assertEqual(run_build(self.tmp).returncode, 0)
        before = db_hash(self.tmp)
        os.rename(os.path.join(self.tmp, 'raw', 'weather_SoFi_Stadium.json'),
                  os.path.join(self.tmp, 'raw', 'weather_SoFi_Stadium.json.bak'))
        r = run_build(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('BUILD REFUSED', r.stderr + r.stdout)
        self.assertEqual(db_hash(self.tmp), before)

    def test_broken_schema_preserves_db(self):
        self.assertEqual(run_build(self.tmp).returncode, 0)
        before = db_hash(self.tmp)
        p = os.path.join(self.tmp, 'db', 'schema.sql')
        open(p, 'a').write('\nCREATE TABLE matches (oops);\n')  # duplicate table -> mid-build failure
        r = run_build(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(db_hash(self.tmp), before)

    def test_crosscheck_ids_must_cover_1_to_104(self):
        p = os.path.join(self.tmp, 'data', 'fifa_crosscheck.csv')
        rows = list(csv.reader(open(p)))
        rows[1][0] = '999'  # break the 1..104 coverage
        with open(p, 'w', newline='') as f:
            csv.writer(f).writerows(rows)
        r = run_build(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('BUILD REFUSED', r.stderr + r.stdout)

if __name__ == '__main__':
    unittest.main()
