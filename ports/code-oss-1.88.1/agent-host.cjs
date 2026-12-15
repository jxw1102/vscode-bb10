// Runs under the SSH host's Code Server Node. One request per SSH channel.
// User data arrives as JSON on stdin, never as part of a shell command.
'use strict';
const { spawn } = require('node:child_process');
const readline = require('node:readline');
const input = readline.createInterface({input:process.stdin, terminal:false});
let child, timer, httpRequest, finished = false;
function finish(error, text) {
  if (finished) return;
  finished = true;
  clearTimeout(timer);
  httpRequest?.destroy();
  if (child && child.exitCode === null) child.kill();
  process.stdout.write(JSON.stringify({error,text})+'\n',()=>process.exit(0));
}
input.once('close',()=>finish('Request cancelled.'));
input.once('line',line=>{
  let request;
  try { request = JSON.parse(line); } catch { return finish('Invalid request.'); }
  const {provider, prompt, folder, inline} = request;
  if (typeof prompt !== 'string' || !prompt || prompt.length>40000 || !folder.startsWith('/'))
    return finish('Invalid prompt or workspace.');
  const env = {...process.env};
  env.PATH = [env.HOME+'/.local/bin',env.HOME+'/.grok/bin',env.HOME+'/.npm-global/bin',
    '/opt/homebrew/bin','/usr/local/bin',env.PATH].join(':');
  env.NO_COLOR='1';
  if (provider==='ollama') {
    const {model,port}=request.local||{};
    if (!Number.isInteger(port) || port<1024 || port>65535 || typeof model!=='string' ||
        !/^[a-zA-Z0-9._:/-]{1,120}$/.test(model)) return finish('Choose a local Ollama model on the SSH host.');
    const settings={model,stream:false,options:{temperature:0.1,num_predict:inline?100:1800}};
    if(inline) {
      const {before,after}=JSON.parse(prompt.slice(prompt.indexOf('\n')+1));
      settings.prompt=before;
      settings.options.stop=["\n\n"];
      settings.suffix=after||'\n';
    } else {
      settings.messages=[{role:'user',content:prompt}];
    }
    const body=JSON.stringify(settings);
    timer=setTimeout(()=>finish('Ollama timed out.'),inline?30000:120000);
    httpRequest=require('node:http').request({
      hostname:'127.0.0.1',port,method:'POST',path:inline?'/api/generate':'/api/chat',
      headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(body)}
    },res=>{
      let value='';
      res.setEncoding('utf8');
      res.on('data',part=>{value+=part;if(value.length>1000000)finish('Response too long.');});
      res.on('error',()=>finish('Ollama stopped responding.'));
      res.on('end',()=>{
        if(res.statusCode!==200)return finish('Ollama could not run the model. Check its name on the SSH host.');
        try {
          const result=JSON.parse(value);
          const answer=inline?result.response:result.message?.content;
          if(typeof answer!=='string'||!answer.trim())return finish('Empty Ollama response.');
          finish(undefined,answer);
        } catch {finish('Invalid Ollama response.');}
      });
    });
    httpRequest.on('error',()=>finish('Start Ollama on the SSH host and check its port.'));
    httpRequest.end(body);
    return;
  }
  // Leave tool availability and approvals to the host for explicit chat tasks.
  // Inline completions, explanations and preview requests stay read-only.
  const task=request.hostTask===true && !inline;
  let binary, args;
  switch (provider) {
    case 'custom':
    case 'copilot':
      if (provider === 'custom') {
        if (!env.COPILOT_PROVIDER_BASE_URL || !env.COPILOT_MODEL)
          return finish('Configure COPILOT_PROVIDER_BASE_URL and COPILOT_MODEL on the SSH host.');
      } else {
        for (const key of ['COPILOT_PROVIDER_BASE_URL','COPILOT_PROVIDER_TYPE','COPILOT_PROVIDER_API_KEY','COPILOT_MODEL'])
          delete env[key];
      }
      binary='copilot';
      args=task ? ['--silent','--no-color','--stream','off','--prompt',prompt] :
        ['--silent','--no-color','--no-ask-user','--no-custom-instructions',
        '--disable-builtin-mcps','--stream','off','--available-tools','--prompt',prompt];
      break;
    case 'claude':
      binary='claude';
      args=['--print','--output-format','text','--no-session-persistence'];
      if(!task)args.push('--strict-mcp-config','--tools','');
      break;
    case 'codex':
      binary='codex';
      args=['exec','--ephemeral','--color','never','--skip-git-repo-check'];
      if(!task)args.push('--sandbox','read-only');
      args.push('-');
      break;
    case 'grok':
      binary='grok';
      args=task ? ['--single',prompt] : ['--no-memory','--no-subagents','--disable-web-search','--permission-mode','plan','--tools','','--single',prompt];
      break;
    default: return finish('Unknown SSH provider.');
  }
  if(!task)timer=setTimeout(()=>finish('Provider timed out. Try again or switch providers.'),inline ? 30000 : 120000);
  child=spawn(binary,args,{cwd:folder,env,stdio:['pipe','pipe','pipe']});
  let text='', diagnostic='';
  child.on('error',()=>finish('Cannot start '+binary+'. Check the remote installation and workspace.'));
  child.stdout.setEncoding('utf8').on('data',chunk=>{
    text+=chunk;
    if (text.length>64000) finish('Response too long. Select a smaller section.');
  });
  child.stderr.setEncoding('utf8').on('data',chunk=>{diagnostic=(diagnostic+chunk).slice(-4096);});
  child.stdin.on('error',()=>{});
  child.stdin.end(provider==='claude'||provider==='codex' ? prompt : undefined);
  child.on('close',code=>{
    if (code!==0 || !text.trim()) {
      // Never forward CLI logs, which may contain local paths or account data.
      if (/quota|rate limit|insufficient credits/i.test(diagnostic+text)) return finish('Provider quota exceeded.');
      if (/unauthorized|authentication|log in|login|sign in/i.test(diagnostic+text)) return finish('Sign in to '+binary+' on the SSH host.');
      if (task && /requires? approval|permission denied|not allowed|approval required/i.test(diagnostic+text))
        return finish(binary+' needs permission on the SSH host. Check the provider’s tool permissions.');
      return finish(binary+' returned no answer (exit '+code+'). Check the remote CLI and sign-in.');
    }
    finish(undefined,text);
  });
});
