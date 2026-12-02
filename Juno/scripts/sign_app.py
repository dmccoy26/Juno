"""Seal Juno with a pinned existing local identity; never weaken ACLs or fall back."""
import json,re,subprocess,plistlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def sign(app):
    identity=json.loads((ROOT/'packaging/signing.json').read_text())['identity_sha1']
    if not re.fullmatch(r'[A-Fa-f0-9]{40}',identity):raise RuntimeError('Invalid pinned signing identity')
    available=subprocess.check_output(['security','find-identity','-v','-p','codesigning'],text=True)
    if identity.upper() not in available.upper():raise RuntimeError('Restore the pinned signing identity; no replacement or ad hoc fallback is allowed.')
    identifier=plistlib.loads((Path(app)/'Contents/Info.plist').read_bytes())['CFBundleIdentifier']
    if identifier not in {'com.dmccoy.juno','com.dmccoy.juno.development'}:raise RuntimeError('Unexpected Juno bundle identity')
    requirement=f'=designated => identifier "{identifier}" and certificate leaf = H"{identity}"'
    subprocess.run(['codesign','--force','--sign',identity,'--identifier',identifier,'--requirements',requirement,str(app)],check=True)
    subprocess.run(['codesign','--verify','--deep','--strict',str(app)],check=True)
