import hashlib, json, pathlib, shutil, stat, sys, tempfile, unittest, zipfile
from contextlib import ExitStack
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'infra/scripts'))
import common
import backup


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name)
        self.stack=ExitStack(); self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.object(common,'CLIENTS',self.root/'clients'))
        self.stack.enter_context(patch.object(common,'STATE',self.root/'.harness'))
        self.client=self.root/'clients/demo'; self.client.mkdir(parents=True)
        self.files={'knowledge/config.json':b'{"client":"demo"}', 'input/2026-11-10/original.pdf':b'%PDF-original',
                    'output/content/draft/topic/content.md':b'# Original', 'README.md':b'# Demo'}
        for name,data in self.files.items():
            p=self.client/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
        self.archive=self.root/'backup.zip'

    def archive_bytes(self, extra=None, change=None, client='demo'):
        data={'knowledge/new.txt':b'new evidence','output/nested/file.txt':b'output'}
        records=[{'path':p,'size':len(v),'sha256':hashlib.sha256(v).hexdigest()} for p,v in data.items()]
        manifest={'schema_version':1,'client':client,'total_bytes':sum(len(x) for x in data.values()),'files':records}
        with zipfile.ZipFile(self.archive,'w') as z:
            z.writestr('manifest.json',json.dumps(manifest))
            for name,body in data.items(): z.writestr('files/'+name,change if change is not None and name=='output/nested/file.txt' else body)
            if extra: z.writestr(*extra)
        return manifest

    def test_backup_is_dry_run_by_default(self):
        report=backup.backup('demo',self.archive)
        self.assertEqual(report['files'],4); self.assertFalse(self.archive.exists())
        self.assertFalse(common.STATE.exists())

    def test_roundtrip_deleted_client_and_identical_restore(self):
        backup.backup('demo',self.archive,apply=True)
        with zipfile.ZipFile(self.archive) as z:
            m=json.loads(z.read('manifest.json'))
            self.assertEqual(m['client'],'demo'); self.assertEqual(len(m['files']),4)
        shutil.rmtree(self.client)
        report=backup.restore('demo',self.archive)
        self.assertEqual(report['new_files'],4); self.assertFalse(self.client.exists())
        backup.restore('demo',self.archive,apply=True)
        for name,data in self.files.items(): self.assertEqual((self.client/name).read_bytes(),data)
        self.assertEqual(backup.restore('demo',self.archive,apply=True)['new_files'],0)

    def test_original_input_and_client_only_scope(self):
        other=self.root/'clients/other'; other.mkdir(); (other/'secret.txt').write_text('other')
        (self.client/'knowledge/.env').write_text('SECRET=value')
        (self.client/'knowledge/.harness').mkdir(); (self.client/'knowledge/.harness/profile').write_text('login')
        report=backup.backup('demo',self.archive,True)
        self.assertIn('knowledge/.env',report['excluded_secrets'])
        with zipfile.ZipFile(self.archive) as z:
            names=z.namelist()
            self.assertIn('files/input/2026-11-10/original.pdf',names)
            self.assertFalse(any('.env' in p or 'other' in p or 'profile' in p for p in names))
        self.assertEqual((self.client/'input/2026-11-10/original.pdf').read_bytes(),b'%PDF-original')

    def test_checksum_failure_causes_no_partial_restore(self):
        self.archive_bytes(change=b'tamper')
        with self.assertRaises(ValueError): backup.restore('demo',self.archive,True)
        self.assertFalse((self.client/'knowledge/new.txt').exists())
        self.assertFalse(common.STATE.exists())

    def test_traversal_extra_entry_causes_no_writes(self):
        self.archive_bytes(extra=('files/../../escape.txt',b'evil'))
        with self.assertRaises(ValueError): backup.restore('demo',self.archive,True)
        self.assertFalse((self.client/'knowledge/new.txt').exists())
        self.assertFalse((self.root/'escape.txt').exists())
        self.assertFalse(common.STATE.exists())

    def test_manifest_traversal_and_windows_path_aliases(self):
        for name in ('../outside','input/../../outside','input/C:evil','input\\evil','/input/evil','input/file.','input/CON.txt'):
            with self.subTest(path=name):
                with self.assertRaises(ValueError): backup.relative_path(name)

    def test_client_mismatch_no_writes(self):
        self.archive_bytes(client='other')
        with self.assertRaises(ValueError): backup.restore('demo',self.archive,True)
        self.assertFalse((self.client/'knowledge/new.txt').exists())
        self.assertFalse(common.STATE.exists())

    def test_existing_different_file_refused_before_first_write(self):
        self.archive_bytes()
        existing=self.client/'output/nested/file.txt'; existing.parent.mkdir(parents=True); existing.write_bytes(b'existing')
        with self.assertRaises(ValueError): backup.restore('demo',self.archive,True)
        self.assertFalse((self.client/'knowledge/new.txt').exists())
        self.assertEqual(existing.read_bytes(),b'existing')

    def test_zip_symlink_rejected(self):
        self.archive_bytes()
        with zipfile.ZipFile(self.archive,'a') as z:
            info=zipfile.ZipInfo('files/input/link'); info.create_system=3; info.external_attr=(stat.S_IFLNK|0o777)<<16
            z.writestr(info,'../../outside')
        with self.assertRaises(ValueError): backup.restore('demo',self.archive,True)
        self.assertFalse(common.STATE.exists())

    def test_archive_size_limits(self):
        self.archive_bytes()
        with self.assertRaises(ValueError): backup.restore('demo',self.archive,True,max_bytes=2)
        with self.assertRaises(ValueError): backup.backup('demo',self.root/'small.zip',True,max_bytes=2)
        self.assertFalse((self.root/'small.zip').exists())

    def test_backup_refuses_existing_or_recursive_archive(self):
        self.archive.write_bytes(b'existing')
        with self.assertRaises(ValueError): backup.backup('demo',self.archive,True)
        self.assertEqual(self.archive.read_bytes(),b'existing')
        with self.assertRaises(ValueError): backup.backup('demo',self.client/'output/backup.zip',True)

    def test_commit_failure_rolls_back_only_new_files(self):
        self.archive_bytes()
        original_open=pathlib.Path.open
        def fail_second(path, mode='r',*args,**kwargs):
            if mode=='xb' and str(path)==str(self.client/'output/nested/file.txt'):
                raise OSError('Simulated disk error')
            return original_open(path,mode,*args,**kwargs)
        with patch.object(pathlib.Path,'open',fail_second):
            with self.assertRaises(OSError): backup.restore('demo',self.archive,True)
        self.assertFalse((self.client/'knowledge/new.txt').exists())
        self.assertFalse((self.client/'output/nested/file.txt').exists())
        self.assertEqual((self.client/'knowledge/config.json').read_bytes(),self.files['knowledge/config.json'])


if __name__=='__main__': unittest.main()
