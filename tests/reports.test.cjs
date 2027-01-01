const fs=require('node:fs'),assert=require('node:assert/strict')
const html=fs.readFileSync('index.html','utf8')
for(const m of html.matchAll(/<script>([\s\S]*?)<\/script>/g))new Function(m[1])
function part(a,b){
 const start=html.indexOf(a),end=html.indexOf(b,start+1)
 assert(start>=0&&end>start,a)
 return html.slice(start,end)
}
const source=[part('const esc=s=>','const fmtPct'),part('const norm=s=>','const keyOf'),part('function todayISO','/* ---------- data layer'),part('let col={','const loaded'),part('const JM=','const writeDate'),part('const stockUnits=','\n'),part('function duplicateSerial','const serialWarning'),part('const lat=s=>','async function nextSaleNo'),part('let historyLimit','$("#history").addEventListener'),part('const creditPaid=','const creditReady'),part('function creditGroups','$("#aging").addEventListener')].join('\n')
const fields={},$=id=>fields[id]??={value:'',open:true,set textContent(v){this.innerHTML=v}}
const {col,duplicateSerial,priceHistory,renderAging,creditGroups,jInput,addDays,todayISO}=new Function('$',source+'\nreturn {col,duplicateSerial,priceHistory,renderAging,creditGroups,jInput,addDays,todayISO}')($)
const t=todayISO()
col.units.set('u',{status:'stock',serial:'۱۲۳'})
assert(duplicateSerial([{serial:'1-23'}]))
assert(!duplicateSerial([{serial:'123'}],'u'))
assert(duplicateSerial([{serial:'۴۵۶'},{serial:'٤٥٦'}]))
assert(!duplicateSerial([{serial:''},{serial:''}]))
col.customers.set('c',{name:'علی',phone:'0912'})
for(const n of [7,8,30,31,-1])col.creditdebts.set('d'+n,{custId:'c',date:addDays(t,-n),total:100,creditReceipts:[{amount:10},{amount:20,voided:1}]})
const i={name:'گوشی',model:'A',serial:'۱۲۳',price:400,cost:300,qty:1}
col.invoices.set('i',{supplier:'<b>فروشنده</b>',date:t,items:[i],total:300})
col.sales.set('s',{custId:'c',customer:'علی',mode:'credit',date:t,items:[i],total:400})
function aging(){renderAging(creditGroups());return $('#age-results').innerHTML}
assert.deepEqual([...aging().split('<tfoot>')[1].matchAll(/<td>(.*?)<\/td>/g)].map(m=>m[1]),['۴۹۰','۱۸۰','۹۰','۹۰','۸۵۰'])
$('#age-from').value='bad'
assert.match(aging(),/بررسی/)
$('#age-from').value=$('#age-to').value=jInput(t)
assert.match(aging(),/۴۰۰/)
$('#age-from').value=jInput(addDays(t,1))
assert.match(aging(),/بررسی/)
function historyRows(){priceHistory();return $('#hist-results').innerHTML}
assert.match(historyRows(),/&lt;b&gt;/)
$('#hist-item').value='123'
$('#hist-who').value='۰۹۱۲'
assert.match(historyRows(),/۴۰۰/)
assert.doesNotMatch(historyRows(),/۳۰۰/)
$('#hist-who').value=''
$('#hist-type').value='خرید'
assert.match(historyRows(),/۳۰۰/)
assert.doesNotMatch(historyRows(),/۴۰۰/)
col.invoices.get('i').items=Array(51).fill(i)
assert.equal(historyRows().split('<tbody>')[1].split('<tr>').length-1,50)
assert.equal($('#hist-more').hidden,false)
console.log('PASS: scripts, serial normalization, aging, Jalali dates, prices, filters, escaping, page size')
