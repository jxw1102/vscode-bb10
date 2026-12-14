// Test the task service and diagnostic collection in the real workbench.
const vscode = require('vscode');
const assert = require('node:assert/strict');
const wait = ms=>new Promise(resolve=>setTimeout(resolve,ms));

exports.check = async root=>{
  const task = (await vscode.tasks.fetchTasks()).find(t=>t.name==='Check project');
  assert(task,'Missing task from .vscode/tasks.json');
  assert.equal(task.scope.uri.toString(), root.toString());
  const file = vscode.Uri.joinPath(root,'build input.txt');
  const issues = ()=>vscode.languages.getDiagnostics(file).filter(d=>d.source==='Project check');
  const ended = [];
  const listener=vscode.tasks.onDidEndTaskProcess(e=>{
    if (e.execution.task.name===task.name) ended.push(e.exitCode);
  });
  async function run(expected) {
    await vscode.tasks.executeTask(task);
    for(let i=0;i<120 && !ended.length;i++) await wait(100);
    const actual = ended.shift();
    assert.equal(actual,expected,'Task exit '+actual+', expected '+expected);
    for(let i=0;i<70 && issues().length!==expected;i++) await wait(100);
    assert.equal(issues().length,expected,'Unexpected number of Problems entries');
  }
  try {
    await run(1);
    const [diagnostic]=issues();
    assert.equal(diagnostic.message,'Expected ready');
    assert.equal(diagnostic.severity,vscode.DiagnosticSeverity.Error);
    assert.deepEqual([diagnostic.range.start.line,diagnostic.range.start.character],[1,2]);
    const edit=new vscode.WorkspaceEdit();
    edit.replace(file,new vscode.Range(1,2,1,7),'ready');
    const doc=await vscode.workspace.openTextDocument(file);
    assert(await vscode.workspace.applyEdit(edit));
    assert(await doc.save());
    await run(0);
    console.log('Task checked failure, file position, repair and Problems cleanup',root.scheme);
  } finally {listener.dispose();}
};
