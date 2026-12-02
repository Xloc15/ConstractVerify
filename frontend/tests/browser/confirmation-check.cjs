const path=require('path'),fs=require('fs'),assert=require('assert');
const {chromium}=require(path.join(process.env.TEMP,'cv-ui-browser/node_modules/playwright'));
const root=path.resolve(__dirname,'../../..');
const extraction=JSON.parse(fs.readFileSync(root+'/backend/tests/fixtures/cases/case01_clean/extraction.json','utf8'));
extraction.unaccounted_amounts=[{id:'u1',amount:100,raw_text:'100 đồng',context:'Phí 100 đồng',page:1,clause_id:'c1'}];
(async()=>{const browser=await chromium.launch({channel:'msedge',headless:true});try{
const page=await browser.newPage({viewport:{width:1440,height:1000}});const errors=[];page.on('pageerror',e=>errors.push(e.message));page.on('dialog',d=>d.accept());
let last, draft=null,revision=0;
await page.route('**/api/**',async route=>{const p=new URL(route.request().url()).pathname;if(!p.startsWith('/api/'))return route.continue();
if(p.endsWith('/confirm/review')){last=route.request().postDataJSON();const fields=['principal_stated','amount_received','disbursement_date','interest','repayment'].map(n=>({path:'fields.'+n,value:last.field_overrides?.['fields.'+n]??extraction.fields[n].value,status:'found',confirmed:(last.confirmed_fields||[]).includes('fields.'+n),page:1,quote:extraction.fields[n].raw_text}));const pending=fields.filter(f=>!f.confirmed).map(f=>f.path);return route.fulfill({json:{fields,pending,pending_count:pending.length,confidence_threshold:.8}});}
if(p.endsWith('/confirm/draft')){const body=route.request().postDataJSON();assert.equal(body.revision,revision);draft=body.edits;revision++;}
if(p.endsWith('/extraction')||p.endsWith('/confirm/draft'))return route.fulfill({json:{session_id:'audit',status:'ready',extraction,classification:{scope:'in_scope',lender_kind:'individual',lender_kind_user:'individual'},confirmed:null,page_urls:['/api/sessions/audit/pages/1/image'],draft,draft_revision:revision}});
if(p.endsWith('/image'))return route.fulfill({contentType:'image/png',body:Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZ1sAAAAASUVORK5CYII=','base64')});
return route.fulfill({status:404,body:''});});
await page.goto((process.env.UI_TEST_BASE_URL || 'http://127.0.0.1:5175')+'/sessions/audit/confirm');
const principal=page.locator('[id="fields.principal_stated"]');
await principal.getByRole('button',{name:'Đúng',exact:true}).click();
await page.waitForFunction(()=>document.querySelector('[id="fields.principal_stated"]').textContent.includes('Đã xác nhận'));
await page.getByRole('button',{name:'Sửa Tiền thực nhận (đồng)',exact:true}).click();
await page.getByLabel('Tiền thực nhận (đồng)',{exact:true}).fill('9000000');await page.getByRole('button',{name:'Lưu',exact:true}).click();
await page.waitForTimeout(400);assert(last.confirmed_fields.includes('fields.principal_stated'));assert.equal(last.field_overrides['fields.amount_received'],9000000);
const unknown=page.locator('[id="unaccounted[u1]"]');
await unknown.getByLabel('Chọn cách xử lý').selectOption('part_of_field');await page.waitForTimeout(400);assert(!last.unaccounted_decisions.some(d=>d.action==='part_of_field'&&!d.field));
await unknown.getByLabel('Khoản này thuộc số liệu nào?').selectOption('fields.principal_stated');await unknown.getByLabel('Chọn cách xử lý').selectOption('ignore');await unknown.getByLabel('Lý do',{exact:true}).fill('Không phải khoản thu');await unknown.getByLabel('Chọn cách xử lý').selectOption('part_of_field');assert.equal(await unknown.getByLabel('Khoản này thuộc số liệu nào?').inputValue(),'fields.principal_stated');await unknown.getByLabel('Chọn cách xử lý').selectOption('ignore');assert.equal(await unknown.getByLabel('Lý do',{exact:true}).inputValue(),'Không phải khoản thu');
await page.getByRole('button',{name:'Lưu bản nháp trong phiên'}).click();await page.getByText('Đã lưu bản nháp trong phiên. Bản nháp sẽ hết hạn cùng phiên.').waitFor();await page.reload();await page.getByText('9.000.000',{exact:true}).waitFor();assert.equal(await page.getByLabel('Lý do',{exact:true}).inputValue(),'Không phải khoản thu');
await page.setViewportSize({width:390,height:844});await principal.getByRole('button',{name:'Trang 1'}).click();await page.locator('.source-pane.open').waitFor();assert(await page.locator('.source-pane').isVisible());assert(!(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth)));
assert.deepEqual(errors,[]);console.log('Confirmed: unrelated acknowledgement preserved; branch choices preserved; partial link never sent; saved draft survives reload; source opens on mobile; no browser errors or overflow.');
}finally{await browser.close()}})().catch(e=>{console.error(e);process.exitCode=1});
