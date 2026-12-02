"""Verify changed builds can reuse a disposable Keychain item without prompts."""
import plistlib,subprocess,tempfile,uuid
from pathlib import Path
from sign_app import sign
SOURCE=r'''
import Foundation
import Security
let service=CommandLine.arguments[1]
var q:[String:Any]=[kSecClass as String:kSecClassGenericPassword,kSecAttrService as String:service,kSecAttrAccount as String:"synthetic"]
if CommandLine.arguments[2]=="create" {
 q[kSecValueData as String]=Data("disposable".utf8)
 precondition(SecItemAdd(q as CFDictionary,nil)==errSecSuccess)
} else {
 q[kSecUseAuthenticationUI as String]=kSecUseAuthenticationUIFail
 q[kSecReturnData as String]=true
 var data:CFTypeRef?
 let status=SecItemCopyMatching(q as CFDictionary,&data)
 precondition(status==errSecSuccess,"Changed signed build requested authentication: \(status)")
 precondition(data as? Data == Data("disposable".utf8))
}
print("synthetic build REVISION")
'''
def main():
 service='com.dmccoy.juno.synthetic-signing.'+str(uuid.uuid4())
 with tempfile.TemporaryDirectory(prefix='juno-signing-') as folder:
  root=Path(folder);requirements=[];hashes=[]
  try:
   for version in (1,2):
    app=root/f'{version}.app';binary=app/'Contents/MacOS/Juno';binary.parent.mkdir(parents=True)
    (app/'Contents/Info.plist').write_bytes(plistlib.dumps(dict(CFBundleIdentifier='com.dmccoy.juno',CFBundleExecutable='Juno',CFBundlePackageType='APPL',CFBundleVersion=str(version))))
    source=root/'main.swift';source.write_text(SOURCE.replace('REVISION',str(version)))
    subprocess.run(['xcrun','swiftc',str(source),'-o',str(binary)],check=True)
    sign(app)
    output=subprocess.check_output(['codesign','-d','-r-',str(app)],stderr=subprocess.STDOUT,text=True)
    requirements.append(output.split('designated => ',1)[1].strip())
    hashes.append(subprocess.check_output(['codesign','-d','--verbose=4',str(app)],stderr=subprocess.STDOUT,text=True).split('CDHash=',1)[1].splitlines()[0])
    subprocess.run([str(binary),service,'create' if version==1 else 'read'],check=True,timeout=20)
   assert requirements[0]==requirements[1] and hashes[0]!=hashes[1]
   subprocess.run(['codesign','--force','--sign','-',str(app)],check=True,stdout=subprocess.DEVNULL)
   result=subprocess.run(['codesign','--verify','-R','='+requirements[0],str(app)],capture_output=True)
   assert result.returncode!=0,'Ad hoc replacement satisfied certificate-pinned requirement'
   print('PASS changed signed builds reuse synthetic credentials without UI; ad hoc replacement rejected')
  finally:
   subprocess.run(['security','delete-generic-password','-s',service,'-a','synthetic'],capture_output=True)
if __name__=='__main__':main()
