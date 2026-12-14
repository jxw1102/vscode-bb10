// Run with node against the staged 1.88.1 desktop bundles.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const root = process.argv[2] || 'out/code-oss-1.88.1-bb10-app/out/vs';
function bundle(name) {
  const code = fs.readFileSync(path.join(root, name+'.js'), 'utf8');
  new (require('node:vm').Script)(code, {filename:name});
  return code;
}
function testBrackets() {
  const code = bundle('workbench/workbench.desktop.main');
  const method = code.match(/parseDocumentFromTextBuffer\(\w+,\w+,\w+\)\{.{1,1200}?(?=getBracketsInRange\()/)[0];
  const failure = code.match(/throw Object.assign\(new Error\("Invalid offset"\),\{name:"BracketCacheOffsetError"\}\)/)[0];
  const model = {text:'(new text)'};
  const previous = {};
  const edits = [{}];
  let calls = 0, first;
  const parser = {
    parseDocument(tokenizer, changes, cache, immutable) {
      assert.equal(immutable, true);
      assert.equal(tokenizer.model, model);
      if (++calls === 1) {
        first = tokenizer;
        assert.equal(cache, previous);
        assert.equal(changes, edits);
        Function(failure)();
      }
      assert.notEqual(first, tokenizer);
      assert.equal(cache, undefined);
      assert.deepEqual(changes, []);
      return tokenizer.model.text;
    }
  };
  const tree = Function('w','y','return ({'+method+'})')(parser, {
    TextBufferTokenizer: class { constructor(model){this.model = model;} }
  });
  tree.textModel = model;
  assert.equal(tree.parseDocumentFromTextBuffer(edits, previous, true), model.text);
  assert.equal(calls, 2);
  parser.parseDocument = () => { throw new Error('unrelated'); };
  assert.throws(()=>tree.parseDocumentFromTextBuffer(edits,previous,true), /unrelated/);
  calls = 0;
  parser.parseDocument = () => { ++calls; Function(failure)(); };
  assert.throws(()=>tree.parseDocumentFromTextBuffer(edits,previous,true), /Invalid offset/);
  assert.equal(calls, 2);
}
async function testMetadata(name) {
  const code = bundle('code/node/'+name);
  const expr = code.match(/\(\(\)=>\{const target=this.languagePacksFilePath,temp=.{1,450}?\}\)\(\)/)[0];
  const api = expr.match(/(\w+)\.Promises.writeFile/)[1];
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),'bb10-editor-'));
  const file = path.join(dir,'languagepacks.json');
  try {
    const store = {Promises:{...fs.promises}};
    const write = Function(api,'i','return '+expr).bind({languagePacksFilePath:file},store);
    fs.writeFileSync(file,'{}');
    store.Promises.writeFile = async (tmp, data) => {
      await fs.promises.writeFile(tmp,'{');
      assert.deepEqual(JSON.parse(await fs.promises.readFile(file,'utf8')), {});
      await fs.promises.writeFile(tmp,data);
    };
    await write('{"en":{}}');
    assert.deepEqual(JSON.parse(fs.readFileSync(file,'utf8')), {en:{}});
    store.Promises.writeFile = fs.promises.writeFile;
    store.Promises.rename = async () => {throw new Error('rename failed');};
    await assert.rejects(write('{}'), /rename failed/);
    assert.deepEqual(JSON.parse(fs.readFileSync(file,'utf8')), {en:{}});
    assert.deepEqual(fs.readdirSync(dir),['languagepacks.json']);
  } finally { fs.rmSync(dir,{recursive:true,force:true}); }
}
(async () => {
  testBrackets();
  await testMetadata('cliProcessMain');
  await testMetadata('sharedProcess/sharedProcessMain');
  console.log('Passed bracket recovery, concurrent cache reads and failed rename cleanup');
})().catch(error=>{console.error(error);process.exitCode=1;});
