"""Run with python3 tests/browser.py (Playwright, Chromium, poppler-utils)."""
import json, subprocess, threading, shutil
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path(__file__).resolve().parents[1]
class Static(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.path.strip('/') or 'index.html'
        if name not in ('index.html','sw.js','manifest.webmanifest','icon-192.png','icon-512.png','icon-180.png'):
            return self.send_error(404)
        return super().do_GET()

class Remote:
    head = 'initial'
    truncated = False
    def __init__(self):
        self.trees = {'initial':{}}
        self.blobs = {}
        self.commits = {'initial':'initial'}

    @property
    def tree(self):
        return self.trees[self.commits[self.head]]

    def docs(self, collection):
        return [json.loads(self.blobs[v]) for k,v in self.tree.items() if k.startswith('data/'+collection+'/')]

    def route(self, r):
        req = r.request
        if req.url.startswith(url+'/'):
            return r.continue_()
        prefix = 'https://api.github.com/repos/test/fixture/git/'
        if not req.url.startswith(prefix):
            return r.abort()
        op = req.url[len(prefix):].split('?')[0]
        body = req.post_data_json or {}
        key = str(len(self.blobs)+len(self.trees)+len(self.commits))
        if op.startswith('trees/'):
            tree = self.tree if op=='trees/test' else self.trees[op[6:]]
            result = dict(truncated=self.truncated,tree=[dict(type='blob',path=k,sha=v) for k,v in tree.items()])
        elif op.startswith('blobs/'):
            return r.fulfill(body=self.blobs[op[6:]])
        elif op=='ref/heads/test':
            result = dict(object=dict(sha=self.head))
        elif op.startswith('commits/'):
            result = dict(tree=dict(sha=self.commits[op[8:]]))
        elif op=='blobs':
            self.blobs[key] = body['content']
            result = dict(sha=key)
        elif op=='trees':
            tree = self.trees[body['base_tree']].copy()
            for item in body['tree']:
                if item['sha'] is None:
                    tree.pop(item['path'])
                else:
                    tree[item['path']] = item['sha']
            self.trees[key] = tree
            result = dict(sha=key)
        elif op=='commits':
            self.commits[key] = body['tree']
            result = dict(sha=key)
        elif op=='refs/heads/test':
            assert body['force'] is False
            self.head = body['sha']
            result = {}
        else:
            raise AssertionError(op)
        r.fulfill(json=result)

def sync(page):
    page.evaluate('()=>__ghTest.flush()')
    page.wait_for_function('!__ghStatus.pending && __ghStatus.ok')

def device(width,height,setup=False):
    ctx = browser.new_context(viewport=dict(width=width,height=height),is_mobile=True,has_touch=True)
    ctx.route('**/*',remote.route)
    ctx.add_init_script("""if(location.protocol==='http:')localStorage.anbar_gh_cfg=JSON.stringify({owner:'test',repo:'fixture',branch:'test',token:'dummy'})""")
    page = ctx.new_page()
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text) if m.type=='error' and not m.text.startswith('Failed to load resource') else None)
    page.on('dialog',lambda d:d.accept())
    page.set_default_timeout(4500)
    page.clock.set_fixed_time('2026-12-17T12:00:00Z')
    page.goto(url)
    page.fill('#lk-user','tester')
    if setup:
        page.fill('#lk-pass2','demo123')
    else:
        page.fill('#lk-pass','wrong')
        page.click('#lk-go')
        page.wait_for_function('document.querySelector("#lk-err").textContent.length>0')
        page.wait_for_selector("#lk-go:enabled")
    page.fill('#lk-pass','demo123')
    page.click('#lk-go')
    page.wait_for_selector('#lock',state='hidden')
    sync(page)
    tabs = page.locator('[data-tab]')
    assert tabs.count()==13
    for button in tabs.all():
        button.click()
        name = button.get_attribute('data-tab')
        assert page.is_visible('#p-'+name)
        if page.evaluate('document.documentElement.scrollWidth>innerWidth'):
            overflow.append((width,name))
    print(width,'tabs checked',overflow,errors)
    return page

def tab(name):
    page.click('[data-tab="'+name+'"]')

def fill(values):
    for selector,value in values.items():
        page.fill('#'+selector,str(value))

def run():
    global page
    page = device(360,800,True)
    tab('stock')
    for cost in (10000,20000):
        fill({'m-name':'کابل','m-model':'A','m-qty':'۳','m-cost':cost,'m-sale':25000})
        page.evaluate('document.querySelector("#manual-form").requestSubmit()')
        page.wait_for_function('!document.querySelector("#m-name").value')
        sync(page)
    product, = remote.docs('products')
    assert product['qty']==6 and product['avgCost']==15000
    tab('sell')
    page.set_input_files('#id-photo',root/'icon-180.png')
    page.wait_for_function('document.querySelector("#id-status").textContent.includes("در دسترس نیست")')
    page.select_option('.sl-item',index=2)
    page.fill('.sl-qty','2')
    page.fill('.sl-price','25000')
    page.click('[data-pm=inst]')
    fill({'sl-cust':'مشتری','sl-phone':'09000000000','sl-down':10000,'sl-n':3,'sl-mk':10})
    fill({'sl-n':'2.5'})
    page.click('#sl-save')
    assert not remote.docs('sales') and page.is_visible('#sl-save')
    fill({'sl-n':'3'})
    page.click('#sl-save')
    page.wait_for_selector('#p-inst.on')
    sync(page)
    sale, = remote.docs('sales')
    assert (sale['total'],sale['profit'])==(54000,24000)
    assert remote.docs('products')[0]['qty']==4
    assert sorted(x['amount'] for x in remote.docs('payments') if x['src']=='sale')==[10000,14666,14667,14667]
    print('stock, sale and installments passed')
    page.click('[data-ia=close]')
    due=page.locator('#inst-list [data-act=pay-done]').first
    pid=due.get_attribute('data-pid')
    due.click()
    sync(page)
    assert sum(x['amount'] for x in remote.docs('payments') if x['status']=='done')==24666
    page.click(f'#inst-list [data-act=pay-undo][data-pid="{pid}"]')
    sync(page)
    assert sum(x['amount'] for x in remote.docs('payments') if x['status']=='done')==10000
    tab('repairs')
    fill({'r-model':'A','r-fault':'تست','r-cust':'مشتری','r-phone':'09000000000','r-price':8000})
    page.evaluate('document.querySelector("#repair-form").requestSubmit()')
    page.click('[data-ia=close]')
    page.click('[data-act=rv-deliver]')
    sync(page)
    fill({'dl-no':'wrong'})
    page.click('[data-act=rv-dl-go]')
    assert page.is_visible('#dl-no')
    fill({'dl-no':remote.docs('repairs')[0]['rno']})
    page.click('[data-act=rv-dl-go]')
    page.wait_for_selector('#dl-no',state='hidden')
    sync(page)
    assert remote.docs('repairs')[0]['status']=='done'
    print('repair passed')
    tab('buy')
    page.set_input_files('#imp-inv',root/'icon-180.png')
    page.click('#imp-go')
    assert 'در دسترس نیست' in page.inner_text('#imp-status')
    print('AI photo and invoice recognition unavailable, fallback messages passed')
    fill({'i-supplier':'تامین'})
    for field,value in [('name','قاب'),('model','B'),('qty','2'),('cost','4000')]:
        page.fill('.l-'+field,value)
    page.click('#add-pay')
    page.click('#i-save')
    page.wait_for_selector('#p-stock.on')
    sync(page)
    assert remote.docs('invoices')[0]['total']==8000
    assert any(v['amount']==8000 and v['src']=='invoice' for v in remote.docs('payments'))
    tab('count')
    page.fill('#cn-q','کابل')
    page.fill('.cn-in','۵')
    page.press('.cn-in','Tab')
    sync(page)
    def stock():
        return next(p['qty'] for p in remote.docs('products') if p['name']=='کابل')
    assert stock()==5
    tab('people')
    page.select_option('#pp-item',value='p:'+sale['items'][0]['refId'])
    page.click('#pp-add')
    page.click('#pp-save')
    sync(page)
    assert stock()==4 and remote.docs('withdrawals')[0]['total']==15000
    fill({'pp-pay-amt':5000})
    page.click('#pp-pay-save')
    sync(page)
    assert remote.docs('personpay')[0]['amount']==5000
    page.click('[data-act=pp-del-w]')
    sync(page)
    assert stock()==5
    tab('dues')
    fill({'d-party':'آزمایشی','d-amt':5000,'d-due':'۱۴۰۶/۰۲/۰۱','d-chk':'321'})
    page.click('#due-form button')
    sync(page)
    assert any(x.get('checkNo')=='321' for x in remote.docs('payments'))
    tab('costs')
    fill({'sc-name':'اجاره','sc-amt':30000})
    page.click('#shop-form button')
    page.wait_for_function('document.querySelector("#shop-box tr")!==null')
    sync(page)
    assert any(x['src']=='shop' and x['amount']==30000 for x in remote.docs('payments'))
    page.click('[data-cs=personal]')
    fill({'pe-amt':3000,'pe-reason':'پیک'})
    page.check('#pe-shop')
    page.click('#pe-form button')
    sync(page)
    tab('report')
    row=page.locator('#report-box tbody tr').first.locator('td').all_inner_texts()
    print('report',row)
    assert [int(x.replace('٬','')) for x in row[1:4]]==[54000,24000,8000]
    assert int(row[5].replace('٬',''))==28000
    tab('costs')
    page.click('[data-cs=shop]')
    page.click('[data-act=sc-del]')
    sync(page)
    assert not any(x['src']=='shop' for x in remote.docs('payments'))
    print('purchase, count, withdrawal, payments, costs and report passed')
    tab('club')
    fill({'cl-name':'مشتری','cl-phone':'09000000001'})
    page.click('#cl-form button')
    sync(page)
    assert len(remote.docs('customers'))==2
    tab('stock')
    page.check('#m-unit')
    fill({'m-name':'گوشی','m-model':'C','m-serial':'12345','m-cost':35000})
    page.set_input_files('#m-photos',root/'icon-180.png')
    page.evaluate('document.querySelector("#manual-form").requestSubmit()')
    page.wait_for_function('!document.querySelector("#m-name").value')
    sync(page)
    assert remote.docs('photos')[0]['imgs'][0].startswith('data:image/')
    tab('sell')
    page.select_option('.sl-item',value=page.locator('.sl-item option[value^="u:"]').first.get_attribute('value'))
    page.fill('.sl-price','40000')
    page.click('#sl-save')
    page.click('[data-ia=close]')
    sync(page)
    assert remote.docs('units')[0]['status']=='sold'
    assert any(x['profit']==5000 for x in remote.docs('sales'))
    cash=next(k.split('/')[-1][:-5] for k,v in remote.tree.items() if k.startswith('data/sales/') and json.loads(remote.blobs[v])['total']==40000)
    page.click(f'[data-act=sale-del][data-id="{cash}"]')
    page.click(f'[data-act=sale-yes][data-id="{cash}"]')
    sync(page)
    assert remote.docs('units')[0]['status']=='stock'
    tab('models')
    page.locator('.m-pct').first.fill('۲۵')
    page.locator('.m-pct').first.press('Tab')
    sync(page)
    assert any(m['pct']==25 for m in remote.docs('models'))
    print('club, photos, serial unit, cash sale reversal and model margin passed')
    remote.truncated=True
    assert page.evaluate("async()=>{try{await __backupSnapshot(['sales']);return false}catch(e){return e.message==='Incomplete remote tree'}}")
    remote.truncated=False
    for doc in [{'bad"id':{}},{'test':{'items':123}},{'test':{'__proto__':{}}}]:
        bad=dict(app='anbar',v=1,collections={'sales':doc})
        page.set_input_files('#bk-file',dict(name='bad.json',mimeType='application/json',buffer=json.dumps(bad).encode()))
        page.wait_for_timeout(100)
        assert not page.locator('[data-bk=go]').count()
    with page.expect_download() as download:
        page.click('#bk-save')
    backup=json.loads(download.value.path().read_text())
    assert len(backup['collections'])==15
    sync(page)
    with page.expect_popup() as popup:
        page.click('#bk-pdf')
    pdf=popup.value
    pdf.wait_for_selector('#print')
    content=pdf.pdf(format='A4')
    raw=subprocess.check_output(['pdftotext','-','-'],input=content).decode()
    assert 'کابل' in pdf.inner_text('body') and any('ا'<=x<='ی' for x in raw)
    assert remote.docs('settings')[0]['auth']['hash'] not in pdf.inner_text('body')
    print('PDF bytes',len(content))
    pdf.close()
    key=sale['items'][0]['refId']
    page.evaluate("""async key=>{
        const ref=__ghTest.dbApi.collection('products').doc(key);
        await ref.set({...((await ref.get()).data()),qty:99});
    }""",key)
    sync(page)
    assert stock()==99
    page.set_input_files('#bk-file',download.value.path())
    with page.expect_download() as before:
        page.click('[data-bk=go]')
    previous=json.loads(before.value.path().read_text())['collections']
    assert previous['products'][key]['qty']==99 and previous['sales']==backup['collections']['sales']
    page.wait_for_selector('[data-bk=go]',state='detached')
    sync(page)
    assert len(remote.docs('sales'))==1 and stock()==5
    print('restore passed')
    second=device(390,844)
    second.click('[data-tab=stock]')
    assert 'کابل' in second.inner_text('#stock-box')
    second.wait_for_function('!!navigator.serviceWorker.controller')
    # Keep a stale client offline while the first client edits the same product.
    key=sale['items'][0]['refId']
    edit="""async ([key,qty])=>{
        const ref=__ghTest.dbApi.collection('products').doc(key);
        await ref.set({...((await ref.get()).data()),qty});
    }"""
    second.context.set_offline(True)
    second.context.unroute_all()
    assert second.reload().from_service_worker
    second.wait_for_selector('#stock-box tr')
    assert 'کابل' in second.inner_text('#stock-box')
    second.evaluate(edit,[key,7])
    page.evaluate(edit,[key,8])
    sync(page)
    assert stock()==8
    second.context.route('**/*',remote.route)
    second.context.set_offline(False)
    second.evaluate('()=>__ghTest.flush()')
    second.wait_for_function('__ghStatus.conflict && __ghStatus.pending===1')
    assert stock()==8
    second.wait_for_function('document.querySelector("#gh-sync")?.textContent.includes("تداخل")')
    with second.expect_download() as saved:
        second.click('#gh-sync')
    assert json.loads(saved.value.path().read_text())['edits'][0][1]['qty']==7
    print('offline, multi-device conflict and export passed',errors)
    assert not errors and not overflow

if __name__=='__main__':
    import os
    os.chdir(root)
    server=ThreadingHTTPServer(('127.0.0.1',0),Static)
    url='http://127.0.0.1:'+str(server.server_port)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    errors,overflow=[],[]
    remote=Remote()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'])
        run()
        browser.close()
