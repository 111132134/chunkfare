import gzip
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from chunkfare import analyze


class EntryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.dist = self.root / 'dist'
        self.dist.mkdir()
        for name in ('start', 'lib', 'lazy', 'style', 'pic', 'deep'):
            (self.dist / name).write_bytes(name.encode() * 10)
        self.graph = {
            'A': dict(file='start', isEntry=True, imports=['B'], dynamicImports=['C']),
            'B': dict(file='lib', imports=['A'], css=['style']),
            'C': dict(file='lazy', imports=['B'], css=['style'], assets=['pic'], dynamicImports=['D']),
            'D': dict(file='deep', isEntry=True),
        }

    def cli(self, *args):
        manifest = self.root / 'manifest.json'
        manifest.write_text(json.dumps(self.graph))
        return subprocess.run([sys.executable, 'chunkfare.py', str(self.dist),
                               '--manifest', str(manifest), *args], text=True, capture_output=True)

    def test_cycle_dedup_nested_lazy(self):
        result = analyze(self.graph, self.dist)
        entry = result['entries'][0]
        compressed = sum(len(gzip.compress((self.dist / n).read_bytes(), compresslevel=9, mtime=0))
                         for n in ('start', 'lib', 'style'))
        self.assertEqual(entry['initial'], dict(count=3, bytes=130, gzip=compressed))
        self.assertEqual(entry['lazy']['count'], 3)
        self.assertEqual(result['resources']['deep']['lazy'], ['A'])
        self.assertEqual(result['resources']['deep']['initial'], ['D'])

    def test_cli_budget_boundary_and_json(self):
        total = analyze(self.graph, self.dist)['entries'][0]['initial']['gzip']
        self.assertEqual(self.cli('--budget', str(total)).returncode, 0)
        proc = self.cli('--budget', str(total - 1), '--json')
        self.assertEqual(proc.returncode, 1)
        self.assertTrue(json.loads(proc.stdout)['entries'][0]['over'])

    def test_duplicate_keys_cannot_hide_an_entry_or_change_a_file(self):
        manifest = self.root / 'repeated.json'
        for data in ('{"main":{"isEntry":true,"file":"start"},"main":{"isEntry":true,"file":"lib"}}',
                     '{"main":{"isEntry":true,"file":"start","file":"lib"}}'):
            manifest.write_text(data, encoding='utf-8')
            proc = subprocess.run([sys.executable, 'chunkfare.py', self.dist,
                                   '--manifest', manifest, '--budget', '40', '--json'],
                                  text=True, capture_output=True)
            self.assertEqual(proc.returncode, 2)
            self.assertIn('重复', proc.stderr)
            self.assertEqual(proc.stdout, '')

    def test_unknown_ref_missing_file_no_entries(self):
        self.graph['A']['imports'] = ['unknown']
        self.assertEqual(self.cli().returncode, 2)
        self.graph = {'x': {'file': 'nosuch', 'isEntry': True}}
        self.assertEqual(self.cli().returncode, 2)
        self.graph = {}
        self.assertEqual(self.cli().returncode, 2)

    def test_escape(self):
        (self.root / 'secret').touch()
        (self.dist / 'link').symlink_to(self.root / 'secret')
        for name in ('../secret', '/etc/hosts', 'link', 'C:\\lib', 'lib/./x'):
            self.graph['A']['file'] = name
            with self.assertRaises(ValueError):
                analyze(self.graph, self.dist)

    def test_html_escapes_entry_and_refuses_overwrite(self):
        self.graph = {'</script><img>': dict(isEntry=True, file='lib')}
        path = self.root / 'out.html'
        self.assertEqual(self.cli('--html', str(path)).returncode, 0)
        self.assertNotIn('</script><img>', path.read_text(encoding='utf-8'))
        self.assertEqual(self.cli('--html', str(path)).returncode, 2)

    def test_example(self):
        site = Path('examples/site')
        result = analyze(json.loads((site / '.vite/manifest.json').read_text()), site, 1000)
        self.assertEqual([e['over'] for e in result['entries']], [True, False, False])
