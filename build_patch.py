#!/usr/bin/env python3
"""Rebuild patched JARs against the supplied, checksummed upstream distribution.
Requires JDK 21, Python 3; PyYAML is only needed for configuration tests.
No build credentials or locally installed commercial plugin dependencies required.
"""
import os,sys,subprocess,shutil,json,hashlib,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parent; WORK=ROOT/'.build'; DEPS=WORK/'deps'
DEPS.mkdir(parents=True,exist_ok=True)
java_home=os.environ.get('JAVA_HOME')
def tool(name):
 name+=('.exe' if os.name=='nt' else '')
 return str(Path(java_home)/'bin'/name) if java_home else shutil.which(name)
javac=tool('javac');java=tool('java')
if not javac or not java:raise SystemExit('Set JAVA_HOME to JDK 21 (a JRE is not sufficient).')
def run(args,**kwargs):subprocess.run([str(x) for x in args],cwd=ROOT,check=True,**kwargs)
for d in json.loads((ROOT/'build-support/dependencies.json').read_text()):
 p=DEPS/d['file']
 if not p.exists() or hashlib.sha256(p.read_bytes()).hexdigest()!=d['sha256']:
  print('Downloading',d['file'],flush=True)
  request=urllib.request.Request(d['url'],headers={'User-Agent':'Apache-Maven/3.9.9'})
  with urllib.request.urlopen(request,timeout=90) as response:p.write_bytes(response.read())
 if hashlib.sha256(p.read_bytes()).hexdigest()!=d['sha256']:raise SystemExit('Checksum mismatch: '+d['file'])
classes=WORK/'classes';tools=WORK/'tools';tests=WORK/'test-classes'
for d in [classes,tools,tests]:
 if d.exists():shutil.rmtree(d)
 d.mkdir()
sep=os.pathsep
jars=[str(p) for p in DEPS.glob('*.jar') if p.name!='spigot-1.21.jar']
base=ROOT/'build-support/baseline/RPProfessions-1.7.0.jar';cp=sep.join(jars+[str(base)])
sources=(ROOT/'build-support/paper-sources.txt').read_text().splitlines()
run([javac,'--release','21','-encoding','UTF-8','-cp',cp,'-processorpath',DEPS/'lombok.jar','-sourcepath','','-d',classes,*sources])
run([javac,'--release','21','-encoding','UTF-8','-proc:none','-cp',str(DEPS/'spigot-1.21.jar')+sep+cp,'-sourcepath','','-d',classes,'libs/spigot-simple-libs/item-lib/item-lib-v1_21_r1/src/main/java/com/github/spigot_gillesm/item_lib/version/VersionWrapper_1_21_R1.java'])
run([javac,'--release','21','-proc:none','-cp',cp,'-d',tools,'build-support/Relocate.java'])
run([java,'-cp',str(tools)+sep+cp,'Relocate',classes])
from importlib.util import spec_from_file_location,module_from_spec
spec=spec_from_file_location('assemble',ROOT/'build-support/assemble.py');assembly=module_from_spec(spec);spec.loader.exec_module(assembly)
assembly.assemble(classes,ROOT/'dist/plugins')
# Test the packaged JARs, not just loose compilation outputs.
release_cp=sep.join(str(p) for p in (ROOT/'dist/plugins').glob('*.jar'))+sep+sep.join(jars)
run([javac,'--release','21','-proc:none','-cp',release_cp,'-d',tests,*[str(p.relative_to(ROOT)) for p in (ROOT/'tests').glob('*.java')]])
run([java,'-javaagent:'+str(DEPS/'byte-buddy-agent.jar'),'-cp',str(tests)+sep+release_cp,'org.junit.platform.console.ConsoleLauncher','execute','--scan-classpath='+str(tests),'--disable-banner','--disable-ansi-colors'])
run([sys.executable,'tests/test_configs.py'])
print('Build and automated checks passed. See dist/plugins/. Live server acceptance tests are still required.')
