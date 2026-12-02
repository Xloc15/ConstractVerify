const { chromium } = require(require('path').join(process.env.TEMP, 'cv-ui-browser/node_modules/playwright'));
const fs = require('fs');
const path = require('path');
const assert = require('assert');
const root = path.resolve(__dirname, '../../..');
const output = process.env.UI_TEST_OUTPUT || path.join(require('os').tmpdir(), 'cv-ui-review'); fs.mkdirSync(output, {recursive:true});
const sample = JSON.parse(fs.readFileSync(root+'/frontend/src/content/sample-report.json','utf8')).report;
const baseURL = process.env.UI_TEST_BASE_URL || 'http://127.0.0.1:5175';
const report = structuredClone(sample);
const extraction = JSON.parse(fs.readFileSync(root+'/backend/tests/fixtures/cases/case01_clean/extraction.json','utf8'));
extraction.fields.term = {value:null,status:'not_stated',raw_text:null,confidence:null,evidence:null};
report.clause_review = {status:'completed_with_findings', reviewed_clauses:8, total_clauses:8, source_pages:[], scope_needs_verification:false, evidence_needs_review:false};
report.observations = [
  {kind:'prepayment_terms', subject:'Điều kiện trả trước hạn', explanation:'Người vay cần thông báo trước khi tất toán khoản vay.', impact:'Đối chiếu thời hạn báo trước với lịch dự kiến trả nợ.', questions:['Thông báo bằng cách nào?'], evidence:[{quote:'Bên vay phải thông báo bằng văn bản trước 05 ngày khi trả trước hạn.',page:2,clause_id:'c4'}]},
  {kind:'conditional_cost', subject:'Chi phí có điều kiện', explanation:'Chi phí giải quyết tranh chấp chỉ phát sinh khi đủ điều kiện.', questions:['Chi phí có giới hạn và chứng từ không?'], evidence:[{quote:'Bên thua kiện chịu chi phí giải quyết tranh chấp theo thỏa thuận.',page:3,clause_id:'c5'}]},
];
(async()=>{
 const browser=await chromium.launch({channel:'msedge',headless:true});
 const page=await browser.newPage({viewport:{width:1440,height:1000}, reducedMotion:'reduce'});
 const errors=[];page.on('pageerror',e=>errors.push(e.message));
 let scenario='report'; let extractionPending;
 await page.route('**/api/**',async route=>{
   const url=new URL(route.request().url());const p=url.pathname;
   if (!p.startsWith('/api/')) return route.continue();
   if(p==='/api/config') return route.fulfill({json:{max_pages:10,max_upload_mb:10,extraction_mode:'fixture',session_ttl_minutes:60}});
   if(p==='/api/sessions') return route.fulfill({json:{session_id:'ui-fixture'}});
   if(p.endsWith('/pages')) return route.fulfill({json:{session_id:'ui-fixture',page_quality:[]}});
   if(p.endsWith('/extraction') && route.request().method()==='POST') {
     await new Promise(resolve=>{extractionPending=resolve});
     return route.fulfill({status:503,json:{detail:{code:'TIMEOUT',message_vi:'Dịch vụ đọc tài liệu chưa phản hồi. Hãy thử lại.'}}}).catch(()=>{});
   }
   if(scenario==='confirm' && p.endsWith('/extraction')) return route.fulfill({json:{session_id:'ui-fixture',status:'ready',extraction,classification:{scope:'in_scope',lender_kind:'individual',lender_kind_user:'individual'},confirmed:null,page_urls:[]}});
   if(scenario==='confirm' && p.endsWith('/confirm/review')) {
     const edits=route.request().postDataJSON();
     const fields=['principal_stated','amount_received','disbursement_date','interest','repayment'].map(name=>({path:`fields.${name}`,value:extraction.fields[name].value,status:'found',confirmed:(edits.confirmed_fields||[]).includes(`fields.${name}`),quote:extraction.fields[name].raw_text}));
     const pending=fields.filter(f=>!f.confirmed).map(f=>f.path);
     return route.fulfill({json:{fields,pending,pending_count:pending.length,confidence_threshold:.8}});
   }
   if(p.endsWith('/extraction')) return route.fulfill({json:{confirmed:{hash:sample.input_hash},classification:{scope:'in_scope'}}});
   if(p.endsWith('/report')) {
     if(scenario==='error')return route.fulfill({status:503,json:{detail:{code:'TIMEOUT',message_vi:'Dịch vụ phân tích chưa phản hồi. Hãy thử lại.'}}});
     if(scenario==='empty')return route.fulfill({json:{...report,numbers:null,breakdown:null,findings:[],observations:[],verdict:'insufficient',headline:'Chưa đủ dữ liệu để tính lãi.',branch_status:{rule_engine:'ok',clause_analysis:'timeout'}}});
     return route.fulfill({json:report});
   }
   throw new Error('Unexpected API '+p);
 });
 async function fit(name,width){
   await page.setViewportSize({width,height:1000}); await page.waitForTimeout(120);
   const dimensions=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,width:window.innerWidth}));
   assert(dimensions.scroll<=dimensions.width,`${name} overflow at ${width}: ${JSON.stringify(dimensions)}`);
   await page.screenshot({path:path.join(output,`${name}-${width}.png`),fullPage:true});
 }
 await page.goto(baseURL+'/upload'); await page.getByRole('heading',{name:'Kiểm tra hợp đồng mới'}).waitFor();
 await page.evaluate(()=>document.fonts.ready);
 for(const width of [1440,1024,768,390])await fit('upload',width);
 await page.setViewportSize({width:1440,height:1000});
 const image=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aZ1sAAAAASUVORK5CYII=','base64');
 await page.getByLabel('Chọn tệp từ máy',{exact:true}).setInputFiles(Array.from({length:10},(_,i)=>({name:`hop-dong-trang-${i+1}.png`,mimeType:'image/png',buffer:image})));
 await page.getByRole('radio',{name:'Cá nhân',exact:true}).check(); await page.getByRole('checkbox').check();
 await fit('upload-ten-files',1440);await fit('upload-ten-files',390);
 await page.setViewportSize({width:1440,height:1000});
 await page.getByRole('button',{name:'Phân tích hợp đồng',exact:true}).click();
 await page.locator('.analysis-progress [aria-current="step"]').filter({hasText:'Đọc và trích xuất dữ liệu'}).waitFor();
 await fit('upload-waiting',1440);await fit('upload-waiting',390);
 extractionPending(); await page.getByRole('alert').waitFor();await fit('upload-error',1440);
 assert(await page.locator('.file-row').count()===10,'Failed upload must retain files');
 await page.goto(baseURL+'/sessions/ui-fixture/report');await page.getByText(report.headline,{exact:true}).waitFor();
 for(const width of [1440,1024,768,390])await fit('report',width);
 await page.getByText('Xem giải thích, điều khoản và căn cứ',{exact:true}).first().click();
 await fit('report-evidence',390);
 scenario='empty'; await page.reload();await page.getByText('Chưa đủ dữ liệu để tính lãi.',{exact:true}).waitFor();await fit('report-partial',1440);await fit('report-partial',390);
 assert(await page.getByRole('button',{name:'Thử lại phân tích điều khoản'}).isVisible());
 scenario='error';await page.reload();await page.getByRole('alert').waitFor();await fit('report-error',1440);
 scenario='confirm';await page.goto(baseURL+'/sessions/ui-fixture/confirm');
 await page.getByRole('button',{name:'Lịch trả',exact:true}).waitFor();
 await fit('confirm',1440);await fit('confirm',390);
 await page.getByRole('button',{name:'Lịch trả',exact:true}).click();
 assert(await page.locator('[id="fields.repayment"]').evaluate(e=>e===document.activeElement),'Pending link must focus the source field');
 await page.getByRole('button',{name:'Xác nhận dữ liệu',exact:true}).scrollIntoViewIfNeeded();
 await page.screenshot({path:path.join(output,'confirm-action-390.png')});
 assert(errors.length===0,JSON.stringify(errors));
 fs.writeFileSync(path.join(output,'checks.json'),JSON.stringify({fixture_only:true,real_ai_calls:0,widths:[1440,1024,768,390],horizontal_overflow:false,browser_errors:errors,checks:['upload empty','10 files','loading','upload error retains files','report grid','evidence disclosure','partial report','report error','confirm responsive','pending field focus']},null,2));
 console.log('Browser checks passed. Screenshots: '+output);
 await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
