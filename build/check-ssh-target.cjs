const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const os = require('node:os');
const {parseTarget,addHost} = require('../ports/code-oss-1.88.1/ssh-target.cjs');
(async () => {
  for(const s of ['','dev:0','bad host','bad\nHost other','a@b@c','host:65536','-host','a@b:word','host #test']) assert.equal(parseTarget(s), undefined);
  assert.equal(parseTarget('ssh user@[::1]:2222').alias,'ipv6---1-2222');
  for (const input of ['ssh -p 2222 alice@dev.example', 'ssh -p2222 -lalice dev.example',
    'ssh -l alice -p 2222 dev.example', 'ssh -l alice dev.example:2222']) {
    assert.deepEqual(parseTarget(input), parseTarget('alice@dev.example:2222'), input);
  }
  for (const input of ['ssh', 'ssh -p', 'ssh -p 0 dev', 'ssh -p 65536 dev', 'ssh -p -1 dev',
    'ssh -p 22 dev:23', 'ssh -l alice bob@dev', 'ssh -l a -l b dev', 'ssh -p22 -p23 dev',
    'ssh -l a#b dev', 'ssh user@host extra', 'ssh -l a\nHost other', 'ssh -p22 dev;echo']) {
    assert.equal(parseTarget(input), undefined, input);
  }
  assert.deepEqual(parseTarget('ssh -p 2222 user@[::1]'), parseTarget('user@[::1]:2222'));
  const root = await fs.mkdtemp(path.join(os.tmpdir(),'bb-target-'));
  try {
    const file = path.join(root,'.ssh','config');
    const config = {loadFromFS:async()=>({getAllConfiguredHosts:()=>[]})};
    const commands=[];
    const api={window:{showInputBox:async()=>'alice@dev.example:2222',showInformationMessage:async()=>'Connect'},
      commands:{executeCommand:async(...a)=>commands.push(a)},Uri:{file:f=>f},workspace:{textDocuments:[]}};
    await Promise.all([addHost(api,file,config),addHost(api,file,config)]);
    assert.equal((await fs.stat(file)).mode & 0o777, 0o600);
    assert.equal((await fs.stat(path.dirname(file))).mode & 0o777, 0o700);
    const data=await fs.readFile(file,'utf8');
    assert.equal(data,'\nHost dev.example-2222\n    HostName dev.example\n    User alice\n    Port 2222\n');
    assert.deepEqual(commands,[['openremotessh.explorer.refresh'],['openremotessh.explorer.emptyWindowInCurrentWindow',{hostname:'dev.example-2222'}]]);
    await addHost(api,file,{loadFromFS:async()=>({getAllConfiguredHosts:()=>['dev.example-2222']})});
    assert.equal(await fs.readFile(file,'utf8'),data);
    console.log('Passed first-run host creation, permissions, duplicate handling, refresh and connect');
  } finally {await fs.rm(root,{recursive:true,force:true});}
})().catch(err=>{console.error(err);process.exitCode=1;});
