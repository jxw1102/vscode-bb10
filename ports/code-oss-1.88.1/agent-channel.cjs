// Only expose a fixed assistant request to the other built-in UI extension.
'use strict';
const fs = require('node:fs');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname,'agent-host.cjs'),'utf8');
const command = 'exec "$HOME/.vscode-server-oss/bin/e170252f762678dec6ca2cc69aba1570769a5d39/node" -e ' +
  "'" + source.replaceAll("'", "'\\''") + "'";

module.exports = (vscode, resolver) => ({
  async ask(folder,provider,prompt,inline,token,local,agentTask=false) {
    const allowed = () => vscode.workspace.isTrusted && vscode.env.remoteName==='ssh-remote' &&
      folder.scheme==='vscode-remote' && folder.authority===resolver.agentAuthority &&
      vscode.workspace.workspaceFolders?.some(f=>f.uri.toString()===folder.toString());
    const connection=resolver.sshConnection;
    if (!allowed() || !connection?.execChannel) throw Error('Open a trusted SSH folder using the SSH2 backend.');
    if (token.isCancellationRequested) return;
    if (typeof prompt!=='string' || prompt.length>40000) throw Error('Select less code for this request.');
    const hostTask=agentTask===true && !inline && provider!=='ollama';
    const payload=JSON.stringify({provider,prompt,inline:!!inline,folder:folder.path,local,hostTask})+'\n';
    return new Promise((resolve,reject)=>{
      let channel, done=false, data='', cancellation;
      function finish(error,value) {
        if (done) return;
        done=true;
        clearTimeout(timeout);
        cancellation?.dispose();
        channel?.end();
        if (error) reject(Error(error)); else resolve(value);
      }
      const timeout=hostTask ? undefined : setTimeout(()=>finish('SSH provider timed out.'),inline?35000:130000);
      cancellation=token.onCancellationRequested(()=>finish());
      connection.execChannel(command).then(stream=>{
        channel=stream;
        stream.on('error',()=>finish('The SSH provider connection closed.'));
        if (done || !allowed() || resolver.sshConnection!==connection) {
          stream.end();
          return finish();
        }
        stream.stderr.resume();
        stream.setEncoding('utf8');
        stream.on('data',chunk=>{
          data+=chunk;
          if (data.length>400000) return finish('Invalid provider response.');
          if (!data.includes('\n')) return;
          try {
            const result=JSON.parse(data);
            if (!allowed() || token.isCancellationRequested) return finish();
            finish(result.error,result.text);
          } catch { finish('Unexpected response from the SSH host.'); }
        });
        stream.on('close',()=>finish('The host could not start the Code Server assistant.'));
        stream.write(payload);
      },()=>finish('Cannot open a provider channel. Reconnect to SSH.'));
    });
  }
});
