// Exercise the Search Editor against unopened files, including the remote provider.
const vscode = require('vscode');
const assert = require('node:assert/strict');

exports.check = async root => {
  const folder = vscode.Uri.joinPath(root,'search samples');
  const file = name=>vscode.Uri.joinPath(folder,name);
  const write = (name,value)=>vscode.workspace.fs.writeFile(file(name),Buffer.from(value));
  const command = vscode.commands.executeCommand;
  const results = ()=>vscode.workspace.textDocuments.filter(d=>d.uri.scheme==='search-editor');
  async function waitFor(text) {
    for(let i=0;i<100;i++){
      const doc=results().find(d=>d.getText().includes(text));
      if(doc) return doc.getText();
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    throw Error('Missing '+text+' in Search Editor '+JSON.stringify(results().map(d=>d.getText().slice(0,400))));
  }
  await vscode.workspace.fs.createDirectory(folder);
  try {
    await write('项目 1.txt','intro\r\n🍓 ticket=BB123 café\r\nticket=bb999\r\n');
    await write('other.txt','ticket=BB456\n');
    await write('excluded.txt','ticket=BB777\n');
    await write('skip.md','ticket=BB888\n');
    await command('search.action.openNewEditor',{query:'(?<=ticket=)BB[0-9]{3}',
      isRegexp:true,isCaseSensitive:true,filesToInclude:'**/*.txt',filesToExclude:'**/excluded.txt',
      triggerSearch:true,focusResults:true,contextLines:0});
    const text=await waitFor('🍓 ticket=BB123 café');
    assert(text.includes('项目 1.txt') && text.includes('ticket=BB456'),text);
    assert.doesNotMatch(text,/BB777|BB888|bb999/);
    await write('other.txt','ticket=BB654\n');
    await command('rerunSearchEditorSearch');
    const refreshed=await waitFor('ticket=BB654');
    assert(!refreshed.includes('BB456'));
    await command('workbench.action.closeActiveEditor');
    console.log('Search Editor regex, Unicode, filters and refresh passed',root.scheme);
  } finally {
    await vscode.workspace.fs.delete(folder,{recursive:true});
  }
};
