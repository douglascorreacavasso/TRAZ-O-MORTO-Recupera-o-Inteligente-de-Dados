import json,sqlite3,subprocess,sys,tempfile,unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from programa.cain_fixture import benchmark
class CainFixture(unittest.TestCase):
    def test_contiguous_normal_first(self):
        with patch('programa.cain_fixture.planner',side_effect=AssertionError):
            r=benchmark(99,'contiguous')
            self.assertTrue(r['baseline_exact']);self.assertEqual(r['status'],'normal_recovered')
    def test_two_exact_and_overwritten_negative(self):
        for seed in (77,219,311):
            for mode in ('split','swapped','overwritten'):
                r=benchmark(seed,mode)
                self.assertTrue(r['source_unchanged']);self.assertFalse(r['baseline_exact'])
                self.assertEqual(len(r['alternatives']),4)
                expected=0 if mode=='overwritten' else 1
                self.assertEqual(sum(a['exact_verified'] for a in r['alternatives']),expected)
                self.assertEqual(r['status'],'abstention' if not expected else 'exact_fixture_recovered')
    def test_neural_profile_receipts_and_reopen(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'lab.cain-fixture.sqlite'
            one=benchmark(17,'split',path);two=benchmark(17,'swapped',path)
            profile=two['receiver_profile'];self.assertEqual(profile['status'],'cold_start_no_training')
            self.assertEqual((profile['samples'],profile['positive'],profile['negative']),(8,2,6))
            self.assertTrue(profile['restored']);self.assertEqual(profile['initial_sha'],one['receiver_profile']['initial_sha'])
            self.assertEqual(benchmark(17,'split',path)['receiver_profile']['samples'],8)
            with closing(sqlite3.connect(path)) as c:
                n=json.loads(c.execute("SELECT state FROM profiles WHERE name='neural'").fetchone()[0])['snapshot']
                self.assertEqual(n['receiver'],'tom-synthetic-lab');self.assertEqual(len(n['features']),8)
                self.assertIsNone(n['state']['functionalGuard'])
                self.assertEqual(c.execute('SELECT COUNT(*) FROM observations').fetchone()[0],8)
            self.assertFalse((Path(tmp)/'other.cain-fixture.sqlite').exists())
    def test_no_arbitrary_input_and_fallback(self):
        with self.assertRaises(ValueError):benchmark(17,'C:/some/path')
        with patch('programa.cain_fixture.planner',side_effect=OSError):
            self.assertEqual(benchmark(17,'split')['status'],'engine_unavailable')
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'foreign.bin';f.write_bytes(b'synthetic sentinel')
            self.assertEqual(benchmark(17,'split',f)['status'],'engine_unavailable')
            self.assertEqual(f.read_bytes(),b'synthetic sentinel')
    def test_actual_entrypoint(self):
        r=json.loads(subprocess.check_output([sys.executable,'-B','-m','programa','--synthetic-cain','--mode','swapped','--seed','287'],encoding='utf-8'))
        self.assertEqual(r['status'],'exact_fixture_recovered')
if __name__=='__main__':unittest.main()
