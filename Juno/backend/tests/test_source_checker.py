"""Synthetic staged-index regressions; never use the real repository index."""
import os
from pathlib import Path
import shutil
import subprocess
import unittest
from uuid import uuid4


class SourceCheckerTests(unittest.TestCase):
    def test_staged_and_all_safety_matrix(self):
        root = Path(__file__).resolve().parents[2]
        lab = root/'tmp'/('source-check-' + uuid4().hex[:10])
        lab.mkdir(parents=True)
        (lab/'scripts').mkdir()
        shutil.copyfile(root/'scripts/check-source-only.sh',lab/'scripts/check-source-only.sh')
        tokens = []
        results = []
        def git(*args):
            return subprocess.run(['git',*args],cwd=lab,check=True,capture_output=True)
        def check(label, files, expected, all_mode=False, rename=None, corrupt=False, unreadable=False, broken_grep=False):
            git('read-tree','--empty')
            for path in lab.iterdir():
                if path.name in ('.git','scripts','tmp'):continue
                if path.is_dir():shutil.rmtree(path)
                else:path.unlink()
            for name,value in files.items():
                path=lab/name;path.parent.mkdir(parents=True,exist_ok=True)
                path.write_bytes(value if isinstance(value,bytes) else value.encode())
            git('add','--',*files)
            if rename:git('mv',*rename)
            if corrupt:(lab/'.git/index').write_bytes(b'broken index')
            env=os.environ.copy()
            if '.source-allowlist' in files:
                # Owner-reviewed synthetic exceptions in this disposable index only.
                env['SOURCE_ALLOWLIST_REVIEWED']='1'
            if unreadable:(lab/'sample.txt').chmod(0)
            if broken_grep:
                folder=lab/'fake-bin';folder.mkdir();path=folder/'grep'
                path.write_text('#!/bin/sh\nexit 2\n');path.chmod(0o755)
                env['PATH']=str(folder)+':'+env['PATH']
            try:
                process=subprocess.run(['bash','scripts/check-source-only.sh',*(['--all'] if all_mode else [])],cwd=lab,env=env,capture_output=True,text=True,timeout=30)
                self.assertEqual(process.returncode==0,expected,label)
                for token in tokens:self.assertNotIn(token,process.stdout+process.stderr,label)
                self.assertFalse(list((lab/'tmp').glob('source-check.*')),label)
                results.append(label)
            finally:
                if unreadable:(lab/'sample.txt').chmod(0o600)
                if corrupt:(lab/'.git/index').unlink()
        try:
            git('init','-q')
            check('spaces',{'hello world.txt':'safe'},True)
            check('app bundle',{'Test.app/Contents/file':'safe'},False)
            check('renamed archive',{'sample.txt':'safe'},False,rename=('sample.txt','sample.zip'))
            check('empty example',{'.env.example':'# Explanation\nAPI_KEY=\n'},True)
            check('nonempty example',{'.env.example':'API_KEY="'+'YOUR_'+'API_KEY'+'"\n'},False)
            sk='sk-'+'a'*24;tokens.append(sk)
            check('token example',{'.env.example':'API_KEY='+sk},False)
            check('private environment',{'.env':'KEY='},False)
            check('WAL',{'data.sqlite-wal':'safe'},False)
            gh='github_'+'pat_'+'b'*26;tokens.append(gh)
            check('fine grained credential',{'sample.txt':gh},False)
            pk='-----BEGIN '+'PRIVATE KEY-----';tokens.append(pk)
            check('private key cannot be excepted',{'sample.txt':pk,'.source-allowlist':'secret:sample.txt'},False)
            check('corrupted index',{'sample.txt':'safe'},False,corrupt=True)
            check('unreadable tracked file',{'sample.txt':'safe'},False,all_mode=True,unreadable=True)
            bearer='BEARER '+'c'*25;tokens.append(bearer)
            check('uppercase bearer',{'sample.txt':bearer},False)
            check('grep error',{'sample.txt':'safe'},False,broken_grep=True)
            check('excepted nonempty example',{'.env.example':'API_KEY=fictional','.source-allowlist':'secret:.env.example'},False)
            check('excepted empty example',{'.env.example':'# Explanation\nAPI_KEY=\n','.source-allowlist':'secret:.env.example'},True)
            check('binary private key',{'sample.bin':b'\0'+pk.encode(),'.source-allowlist':'secret:sample.bin'},False)
            check('binary token',{'sample.bin':b'\0'+sk.encode()},False)
            check('binary example cannot be excepted',{'.env.example':b'\0API_KEY=value','.source-allowlist':'secret:.env.example'},False)
            self.assertEqual(len(results),19)
        finally:
            shutil.rmtree(lab)


if __name__=='__main__':unittest.main()
