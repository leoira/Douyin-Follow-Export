#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin follow-list exporter (parallel).

Exports the whole follow list of the account the Cookie belongs to:
  <prefix>.txt    one profile URL per line (paste into DouK-Downloader)
  <prefix>.html   avatar wall, sorted by follower count (click a card to open)
  <prefix>.json   data store (sec_uid / nickname / avatar / follower stats)

Existing entries are never duplicated: <prefix>.json is loaded first and only NEW
sec_uids are appended, so re-running is incremental. The txt/html files are always
regenerated from the merged store.

Speed: the API returns at most 20 profiles per request (count>20 is ignored), so the
tool fetches several pages in parallel (--concurrency, default 5) with a short jitter.

Requires: Python 3.9+ and py-mini-racer (pip install py-mini-racer).
"""

import argparse
import json
import os
import random
import sys
import threading
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

try:
    from py_mini_racer import py_mini_racer as pm
except ImportError:
    sys.exit('Missing dependency: run `pip install py-mini-racer` first.')

API_HOST = 'https://www-hj.douyin.com'
UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36')
PAGE = 20  # server-side maximum per request

STUB = (
    'var window=globalThis;var self=globalThis;'
    "var document={createElement:function(){return{style:{},getContext:function(){return{fillText:function(){},measureText:function(){return{width:10}}}}}},body:{},head:{},documentElement:{style:{}},addEventListener:function(){},cookie:'',referrer:'',characterSet:'UTF-8',domain:'www.douyin.com',scripts:[],all:{}};"
    "var navigator={userAgent:'Chrome/137.0.0.0',platform:'Win32',language:'zh-TW',languages:['zh-TW'],hardwareConcurrency:8,maxTouchPoints:0,vendor:'',appVersion:'5.0 (Windows)',webdriver:false,onLine:true,cookieEnabled:true};"
    "var screen={width:1920,height:1080,availWidth:1920,availHeight:1040,colorDepth:24,pixelDepth:24};"
    "var location={href:'https://www.douyin.com/follow',protocol:'https:',host:'www.douyin.com',hostname:'www.douyin.com',pathname:'/follow',search:''};"
    'var localStorage={getItem:function(){return null},setItem:function(){},removeItem:function(){}};'
    'var setInterval=function(){return 0},clearInterval=function(){};'
)

JS_FILES = ['environment.js', 'webmssdk.es5.js', 'a_bogus.js']

BASIC = ('device_platform=webapp&aid=6383&channel=channel_pc_web'
         '&update_version_code=170400&pc_client_type=1'
         '&version_code=170400&version_name=17.4.0&cookie_enabled=true'
         '&screen_width=1920&screen_height=1080&browser_language=zh-TW'
         '&browser_platform=Win32&browser_name=Chrome&browser_version=137.0.0.0'
         '&browser_online=true&engine_name=Blink&engine_version=137.0.0.0'
         '&os_name=Windows&os_version=10&device_memory=8&platform=PC')

HTML_TPL = '''<!doctype html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Douyin Following - Avatar Wall</title>
<style>
body{font-family:'Segoe UI','Microsoft JhengHei',sans-serif;background:#f5f6f8;margin:0;padding:20px}
h1{font-size:20px;margin:6px 4px 6px}
.hint{font-size:12px;color:#888;margin:0 4px 12px;line-height:1.6}
.hint code{background:#eef;padding:1px 5px;border-radius:4px}
.bar{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:0 4px 10px}
.bar .sep{width:1px;height:20px;background:#ddd;margin:0 4px}
.bar .lbl{font-size:12px;color:#999}
.bar button{font:inherit;font-size:13px;padding:6px 12px;border:1px solid #ddd;background:#fff;border-radius:999px;cursor:pointer;color:#444}
.bar button:hover{border-color:#bbb}
.bar button.on{background:#e0245e;border-color:#e0245e;color:#fff}
.bar button.danger{border-color:#e0245e;color:#e0245e}
.bar button.danger:hover{background:#e0245e;color:#fff}
.bar input{font:inherit;font-size:13px;padding:6px 12px;border:1px solid #ddd;border-radius:999px;min-width:190px;outline:none}
#info{font-size:13px;color:#888}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}
.card{position:relative;background:#fff;border-radius:12px;padding:16px 10px 12px;text-align:center;color:#222;box-shadow:0 1px 4px rgba(0,0,0,.08);display:flex;flex-direction:column;align-items:center;gap:6px;min-height:182px;cursor:pointer}
.card:hover{box-shadow:0 3px 10px rgba(0,0,0,.18)}
.card.sel{outline:2px solid #e0245e}
.card.gone{opacity:.6;filter:grayscale(.9)}
.card.excluded{opacity:.45;filter:grayscale(1)}
.card img{width:72px;height:72px;border-radius:50%;background:#eee;object-fit:cover}
.card a{text-decoration:none;color:#222;display:flex;flex-direction:column;align-items:center;gap:6px}
.name{font-size:13px;max-width:120px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.meta{font-size:12px;color:#e0245e;font-weight:600}
.rank{position:absolute;top:6px;left:8px;font-size:11px;color:#bbb}
.badge{position:absolute;top:6px;right:8px;font-size:10px;background:#eee;color:#777;border-radius:999px;padding:2px 7px}
.badge.ex{background:#fde8ef;color:#e0245e}
.chk{position:absolute;left:8px;bottom:8px;width:16px;height:16px;cursor:pointer}
.out{position:fixed;inset:auto 20px 20px 20px;background:#fff;border-radius:12px;box-shadow:0 6px 30px rgba(0,0,0,.25);padding:14px}
.out textarea{width:100%;height:120px;font-family:Consolas,monospace;font-size:12px;border:1px solid #ddd;border-radius:8px;padding:8px}
.out .row{display:flex;gap:8px;justify-content:flex-end;margin-top:8px}
</style>
</head>
<body>
<h1>Douyin Following / 關注頭像牆 — __COUNT__ accounts</h1>
<div class="hint">勾選卡片左下角方格可批次選取；按 <b>下載排除清單</b> 會產生 <code>exclude.txt</code>，把它放到工具資料夾（或與 <code>followed.json</code> 同層），下次執行就不會再把這些人寫進 txt／part。排除狀態會記錄在 json，之後不必再帶檔案。</div>
<div class="bar">
<span class="lbl">篩選</span>
<button data-filter="all" class="on">全部</button>
<button data-filter="active">在關注</button>
<button data-filter="gone">已取關</button>
<button data-filter="excluded">已排除</button>
<span class="sep"></span>
<button data-order="fc-desc" class="on">粉絲數 ↓</button>
<button data-order="fc-asc">粉絲數 ↑</button>
<button data-order="name">昵称</button>
<button data-order="follow">關注順序</button>
<input id="q" type="search" placeholder="搜尋昵称 / 抖音号…">
</div>
<div class="bar">
<button id="selAll">全選目前</button>
<button id="selNone">清除選取</button>
<span class="sep"></span>
<button id="dlExclude" class="danger">下載排除清單 exclude.txt</button>
<button id="dlUrls">下載目前清單 urls.txt</button>
<span id="info"></span>
</div>
<div class="grid" id="grid"></div>
<div class="out" id="out" style="display:none">
<textarea id="outText" readonly></textarea>
<div class="row"><button id="closeOut">關閉</button></div>
</div>
<script>
var DATA = __DATA__;
var grid = document.getElementById('grid');
var info = document.getElementById('info');
var q = document.getElementById('q');
var outBox = document.getElementById('out');
var outText = document.getElementById('outText');
var order = 'fc-desc';
var mode = 'all';
var selected = {};

function fmt(n){ n = Number(n) || 0; if (n >= 100000000) return (n/100000000).toFixed(1) + '億'; if (n >= 10000) return (n/10000).toFixed(1) + '萬'; return n.toLocaleString('en-US'); }
function esc(s){ return String(s == null ? '' : s).replace(/[&<>"]/g, function(c){ return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]; }); }
function urlOf(r){ return 'https://www.douyin.com/user/' + r.sec_uid; }

function filtered(){
  var arr = DATA.slice();
  if (mode === 'active') arr = arr.filter(function(r){ return r.active !== false && r.excluded !== true; });
  else if (mode === 'gone') arr = arr.filter(function(r){ return r.active === false && r.excluded !== true; });
  else if (mode === 'excluded') arr = arr.filter(function(r){ return r.excluded === true; });
  var kw = (q.value || '').trim().toLowerCase();
  if (kw) arr = arr.filter(function(r){ return String(r.nickname || '').toLowerCase().indexOf(kw) >= 0 || String(r.unique_id || '').indexOf(kw) >= 0; });
  if (order === 'fc-desc') arr.sort(function(a,b){ return (b.follower_count||0) - (a.follower_count||0); });
  else if (order === 'fc-asc') arr.sort(function(a,b){ return (a.follower_count||0) - (b.follower_count||0); });
  else if (order === 'name') arr.sort(function(a,b){ return String(a.nickname||'').localeCompare(String(b.nickname||''), 'zh-Hant'); });
  return arr;
}

function counts(){
  var g = 0, x = 0;
  for (var i = 0; i < DATA.length; i++) { if (DATA[i].active === false) g++; if (DATA[i].excluded === true) x++; }
  return {gone: g, excluded: x, sel: Object.keys(selected).length};
}

function render(){
  var arr = filtered();
  var out = [];
  for (var i = 0; i < arr.length; i++) {
    var r = arr[i];
    var cls = 'card';
    if (r.active === false) cls += ' gone';
    if (r.excluded === true) cls += ' excluded';
    if (selected[r.sec_uid]) cls += ' sel';
    out.push('<div class="' + cls + '" data-key="' + esc(r.sec_uid) + '">' +
      '<span class="rank">#' + (i+1) + '</span>' +
      (r.excluded === true ? '<span class="badge ex">已排除</span>' : (r.active === false ? '<span class="badge">已取關</span>' : '')) +
      '<a href="' + urlOf(r) + '" target="_blank"><img loading="lazy" src="' + esc(r.avatar || '') + '" alt="">' +
      '<div class="name">' + esc(r.nickname || '(unnamed)') + '</div></a>' +
      '<div class="meta">粉絲 ' + fmt(r.follower_count) + '</div>' +
      '<input class="chk" type="checkbox"' + (selected[r.sec_uid] ? ' checked' : '') + '></div>');
  }
  grid.innerHTML = out.join('');
  var c = counts();
  info.textContent = '顯示 ' + arr.length + ' / 總 ' + DATA.length + '・已取關 ' + c.gone + '・已排除 ' + c.excluded + '・已選 ' + c.sel;
}

function download(name, text){
  try {
    var blob = new Blob([text], {type: 'text/plain;charset=utf-8'});
    var a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a); a.click(); document.body.removeChild(a);
    setTimeout(function(){ URL.revokeObjectURL(a.href); }, 1500);
  } catch (e) {
    outText.value = text; outBox.style.display = 'block';
  }
}

function picked(){
  var arr = filtered();
  var sel = arr.filter(function(r){ return selected[r.sec_uid]; });
  return sel.length ? sel : arr;
}

grid.addEventListener('click', function(ev){
  var card = ev.target.closest ? ev.target.closest('.card') : null;
  if (!card) return;
  if (ev.target.className === 'chk') {
    var key = card.getAttribute('data-key');
    if (ev.target.checked) selected[key] = true; else delete selected[key];
    card.className = card.className.replace(' sel', '') + (ev.target.checked ? ' sel' : '');
    render();
  }
});

Array.prototype.forEach.call(document.querySelectorAll('[data-filter]'), function(b){
  b.addEventListener('click', function(){
    mode = b.getAttribute('data-filter');
    Array.prototype.forEach.call(document.querySelectorAll('[data-filter]'), function(x){ x.className = (x === b ? 'on' : ''); });
    render();
  });
});
Array.prototype.forEach.call(document.querySelectorAll('[data-order]'), function(b){
  b.addEventListener('click', function(){
    order = b.getAttribute('data-order');
    Array.prototype.forEach.call(document.querySelectorAll('[data-order]'), function(x){ x.className = (x === b ? 'on' : ''); });
    render();
  });
});
document.getElementById('selAll').addEventListener('click', function(){ filtered().forEach(function(r){ selected[r.sec_uid] = true; }); render(); });
document.getElementById('selNone').addEventListener('click', function(){ selected = {}; render(); });
document.getElementById('dlExclude').addEventListener('click', function(){
  var arr = picked();
  download('exclude.txt', arr.map(urlOf).join('\\n') + '\\n');
});
document.getElementById('dlUrls').addEventListener('click', function(){
  var arr = picked();
  download('urls.txt', arr.map(urlOf).join('\\n') + '\\n');
});
document.getElementById('closeOut').addEventListener('click', function(){ outBox.style.display = 'none'; });
q.addEventListener('input', render);
render();
</script>
</body>
</html>
'''


def write_html(path, recs):
    payload = json.dumps([{
        'sec_uid': r.get('sec_uid', ''),
        'nickname': r.get('nickname', ''),
        'avatar': r.get('avatar', ''),
        'follower_count': r.get('follower_count') or 0,
        'unique_id': r.get('unique_id', ''),
        'active': bool(r.get('active', True)),
        'excluded': bool(r.get('excluded')),
        'last_seen': r.get('last_seen', ''),
    } for r in recs], ensure_ascii=False)
    html = HTML_TPL.replace('__COUNT__', str(len(recs))).replace('__DATA__', payload)
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(html)

_TLS = threading.local()


def log(msg):
    print(msg, flush=True)


def build_bundle(js_dir):
    parts = [STUB]
    for name in JS_FILES:
        with open(os.path.join(js_dir, name), encoding='utf-8') as fh:
            parts.append(fh.read())
    return ';\n'.join(parts)


def _engine(bundle):
    """One V8 context per thread (MiniRacer objects are not thread safe)."""
    eng = getattr(_TLS, 'engine', None)
    if eng is None:
        eng = pm.MiniRacer()
        eng.eval(bundle, timeout=60)
        _TLS.engine = eng
    return eng


def sign(bundle, cookie, qs):
    call = ('generate_a_bogus(' + json.dumps(qs) + ',' + json.dumps(UA) + ','
            + json.dumps(cookie) + ')')
    return _engine(bundle).eval(call, timeout=30)


def get(bundle, cookie, path, qs):
    url = API_HOST + path + '?' + qs + '&a_bogus=' + urllib.parse.quote(str(sign(bundle, cookie, qs)))
    headers = {'cookie': cookie, 'user-agent': UA, 'referer': 'https://www.douyin.com/',
               'accept': 'application/json, text/plain, */*'}
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers=headers)
            raw = urllib.request.urlopen(req, timeout=30).read()
            if not raw:
                wait = 5.0 * (attempt + 1)
                log('  empty response (possible rate limit), backing off %ss' % int(wait))
                time.sleep(wait)
                continue
            data = json.loads(raw.decode('utf-8', 'ignore'))
        except Exception as exc:
            log('  request error: %s: %s' % (type(exc).__name__, str(exc)[:90]))
            time.sleep(2.5 * (attempt + 1))
            continue
        if data.get('status_code') == 0:
            return data
        code = data.get('status_code')
        log('  API status_code=%s (%s), retry in %ss' % (code, data.get('status_msg') or '', 2 * (attempt + 1)))
        if code in (8, 2154):
            time.sleep(6.0 * (attempt + 1))
        else:
            time.sleep(2.0 * (attempt + 1))
    return None


def resolve_sec_uid(bundle, cookie, cli_value):
    if cli_value:
        return cli_value
    data = get(bundle, cookie, '/aweme/v1/web/user/profile/self/', BASIC)
    user = (data or {}).get('user') or {}
    sec = user.get('sec_uid')
    if sec:
        log('Resolved own sec_uid via self-profile: %s...' % str(sec)[:16])
        return sec
    return None


def fmt_count(n):
    try:
        n = int(n)
    except Exception:
        return '-'
    if n >= 100000000:
        return '%.1f億' % (n / 100000000.0)
    if n >= 10000:
        return '%.1f萬' % (n / 10000.0)
    return '{:,}'.format(n)


def esc(s):
    s = str(s)
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def page_qs(sec_uid, offset):
    return (BASIC + '&sec_user_id=' + urllib.parse.quote(sec_uid)
            + '&offset=' + str(offset) + '&min_time=0&max_time=0&count=' + str(PAGE)
            + '&source_type=4&gps_access=0&address_book_access=0&is_top=1')


def fetch_block(bundle, cookie, sec_uid, offsets, delay):
    def work(off):
        time.sleep(random.uniform(0, 0.6) * delay)
        data = get(bundle, cookie, '/aweme/v1/web/user/following/list/', page_qs(sec_uid, off))
        time.sleep(delay * random.uniform(0.6, 1.4))
        return off, data
    workers = max(1, min(len(offsets), 16))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return dict(ex.map(work, offsets))


def load_exclude(path):
    """Parse exclude.txt (one URL or sec_uid per line)."""
    keys = set()
    if not path or not os.path.exists(path):
        return keys
    with open(path, encoding='utf-8') as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith('#'):
                continue
            if '/user/' in line:
                line = line.rsplit('/user/', 1)[1]
            keys.add(line.split('?')[0].split('/')[0])
    return keys


def mark_status(recs, seen_now, today):
    """Flag who is still followed. Records keep their data either way (never deleted)."""
    gone = 0
    for rec in recs:
        key = rec.get('sec_uid')
        if key in seen_now:
            rec['active'] = True
            rec['last_seen'] = today
        else:
            if rec.get('active', True):
                gone += 1
            rec['active'] = False
            if not rec.get('last_seen'):
                rec['last_seen'] = ''
    return gone


def save_store(path, recs):
    try:
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(recs, fh, ensure_ascii=False)
        return True
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser(description='Export a Douyin follow list.')
    ap.add_argument('--cookie', help='full Cookie header string')
    ap.add_argument('--cookie-file', help='file containing the Cookie header')
    ap.add_argument('--sec-uid', help='whose follow list (defaults to the Cookie account)')
    ap.add_argument('--out-prefix', default='followed', help='output prefix (default: followed)')
    ap.add_argument('--js-dir', default=None, help='folder holding the signing JS (default: ./js)')
    ap.add_argument('--pages', type=int, default=0, help='max pages to fetch (0 = until the end)')
    ap.add_argument('--concurrency', type=int, default=5, help='parallel requests (default 5, max 16)')
    ap.add_argument('--delay', type=float, default=0.15, help='extra pause per request in seconds (default 0.15)')
    ap.add_argument('--split', type=int, default=0, help='also write chunked txt files, N URLs each (0 = off)')
    ap.add_argument('--exclude', default=None,
                    help='exclude.txt exported from the HTML (default: ./exclude.txt if present)')
    ap.add_argument('--prune', action='store_true',
                    help='exclude accounts you have unfollowed from the txt/part files (json keeps them)')
    ap.add_argument('--sort', default='followers', choices=['followers', 'name', 'none'],
                    help='output order: followers (default, high to low), name, or none (follow order)')
    args = ap.parse_args()

    if sys.stdout.encoding and sys.stdout.encoding.lower() not in ('utf-8', 'utf8'):
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        except Exception:
            pass

    cookie = args.cookie or ''
    if args.cookie_file:
        with open(args.cookie_file, encoding='utf-8') as fh:
            cookie = fh.read().strip()
    cookie = cookie.replace('\r', '').replace('\n', '')
    if cookie.lower().startswith('cookie:'):
        cookie = cookie[7:].strip()
    if not cookie or 'sessionid' not in cookie:
        sys.exit('No usable Cookie (need --cookie / --cookie-file containing sessionid).')

    js_dir = args.js_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'js')
    bundle = build_bundle(js_dir)

    sec_uid = resolve_sec_uid(bundle, cookie, args.sec_uid)
    if not sec_uid:
        sys.exit('Could not resolve sec_uid (pass --sec-uid explicitly).')

    data_file = args.out_prefix + '.json'
    txt_file = args.out_prefix + '.txt'
    html_file = args.out_prefix + '.html'

    merged = []
    known = set()
    if os.path.exists(data_file):
        try:
            for rec in json.load(open(data_file, encoding='utf-8')):
                key = rec.get('sec_uid')
                if key and key not in known:
                    known.add(key)
                    merged.append(rec)
            log('Existing store loaded: %d entries (they will not be duplicated).' % len(merged))
        except Exception:
            log('Could not read existing %s; starting fresh.' % data_file)

    by_uid = dict((r['sec_uid'], r) for r in merged if r.get('sec_uid'))
    refreshed = 0

    exc_path = args.exclude or os.path.join(os.getcwd(), 'exclude.txt')
    excluded_keys = load_exclude(exc_path)
    have_file = os.path.exists(exc_path)
    if have_file:
        log('Exclude list: %d entries from %s (this file is authoritative).'
            % (len(excluded_keys), exc_path))
        for rec in merged:
            rec['excluded'] = rec.get('sec_uid') in excluded_keys
    else:
        for rec in merged:
            if rec.get('excluded'):
                excluded_keys.add(rec['sec_uid'])
    today = time.strftime('%Y-%m-%d')
    seen_now = set()
    completed = False
    offset = 0
    pages = 0
    new_total = 0
    claimed_total = 0
    started = time.time()
    conc = max(1, min(args.concurrency, 16))
    page_times = []

    while True:
        if args.pages and pages >= args.pages:
            log('Reached --pages limit (%d); stopping early.' % args.pages)
            break
        todo = conc
        if claimed_total:
            todo = max(1, min(conc, (claimed_total - offset) // PAGE + 1))
        if args.pages:
            todo = max(1, min(todo, args.pages - pages))
        offsets = [offset + i * PAGE for i in range(todo)]

        block_started = time.time()
        block = fetch_block(bundle, cookie, sec_uid, offsets, args.delay)
        block_pages = 0
        stop = False
        for off in offsets:
            data = block.get(off)
            if data is None:
                log('Stopping: page at offset %s failed after retries.' % off)
                stop = True
                break
            arr = data.get('followings') or []
            if not arr:
                log('Reached the end: empty batch at offset %s.' % off)
                completed = True
                stop = True
                break
            if not claimed_total:
                claimed_total = data.get('total') or 0
            new_here = 0
            for item in arr:
                key = item.get('sec_uid')
                if not key:
                    continue
                fresh = {
                    'nickname': item.get('nickname') or '',
                    'avatar': ((item.get('avatar_thumb') or {}).get('url_list') or [''])[0],
                    'follower_count': item.get('follower_count') or 0,
                    'total_favorited': item.get('total_favorited') or 0,
                    'aweme_count': item.get('aweme_count') or 0,
                    'unique_id': item.get('unique_id') or '',
                }
                if key in known:
                    seen_now.add(key)
                    old = by_uid.get(key)
                    if old is not None:
                        if old.get('follower_count') != fresh['follower_count']:
                            refreshed += 1
                        old.update(fresh)
                    continue
                known.add(key)
                new_here += 1
                rec = {'sec_uid': key}
                rec.update(fresh)
                rec['active'] = True
                rec['first_seen'] = today
                rec['last_seen'] = today
                seen_now.add(key)
                merged.append(rec)
                by_uid[key] = rec
            new_total += new_here
            pages += 1
            block_pages += 1
            elapsed = time.time() - started
            total_pages = ((claimed_total + PAGE - 1) // PAGE) if claimed_total else 0
            avg = (sum(page_times) / len(page_times)) if page_times else (elapsed / max(1, pages))
            eta = ''
            if total_pages:
                eta = ' | ETA ~%ds' % int(avg * max(0, total_pages - pages))
            if pages % 20 == 0:
                save_store(data_file, merged)
                log('  checkpoint saved: %d entries' % len(merged))
            log('page %d/%s (offset %d): %d fetched, +%d new, +%d this run, store %d (%.1fs)%s'
                % (pages, total_pages or '?', off, len(arr), new_here, new_total, len(merged), elapsed, eta))
            if not data.get('has_more'):
                log('Server reports has_more=false; reached the end.')
                completed = True
                stop = True
                break
        if block_pages:
            page_times.append((time.time() - block_started) / block_pages)
            page_times = page_times[-20:]
        if stop:
            break
        offset = offsets[-1] + PAGE

    if not merged:
        sys.exit('Nothing exported.')

    gone = 0
    if completed:
        gone = mark_status(merged, seen_now, today)
        log('Sweep complete: %d currently following, %d kept from before (unfollowed).'
            % (len(seen_now), len(merged) - len(seen_now)))
    else:
        log('Partial run (not complete): follow status left untouched, nothing was dropped.')

    if args.sort == 'followers':
        ordered = sorted(merged, key=lambda r: (r.get('follower_count') or 0), reverse=True)
        sort_label = 'sorted by follower count (high to low) / 按粉絲數由多到少'
    elif args.sort == 'name':
        ordered = sorted(merged, key=lambda r: (r.get('nickname') or ''))
        sort_label = 'sorted by nickname / 按昵称排序'
    else:
        ordered = merged
        sort_label = 'in follow order / 按關注順序'

    out_recs = [r for r in ordered if not r.get('excluded')]
    dropped_ex = len(ordered) - len(out_recs)
    if args.prune:
        before = len(out_recs)
        out_recs = [r for r in out_recs if r.get('active', True)]
        log('Pruned %d unfollowed accounts from txt/part (json keeps them).' % (before - len(out_recs)))
    if dropped_ex:
        log('Skipped %d excluded accounts in txt/part (json keeps them; remove from exclude.txt to restore).'
            % dropped_ex)
    urls = ['https://www.douyin.com/user/' + rec['sec_uid'] for rec in out_recs]
    with open(txt_file, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(urls) + '\n')
    with open(data_file, 'w', encoding='utf-8') as fh:
        json.dump(ordered, fh, ensure_ascii=False, indent=1)

    if args.split and args.split > 0:
        n = 0
        for i in range(0, len(urls), args.split):
            n += 1
            name = '%s_part%02d.txt' % (args.out_prefix, n)
            with open(name, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(urls[i:i + args.split]) + '\n')
        log('Split: wrote %d chunk files of up to %d URLs each.' % (n, args.split))

    write_html(html_file, ordered)
    if excluded_keys:
        try:
            with open(exc_path, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join('https://www.douyin.com/user/' + k for k in sorted(excluded_keys)) + '\n')
            log('exclude.txt updated: %d entries (%s)' % (len(excluded_keys), exc_path))
        except Exception as exc:
            log('Could not write exclude.txt: %s' % exc)
    log('DONE. %d pages in %.1fs | new this run: %d | refreshed: %d | unfollowed now: %d | store: %d'
        % (pages, time.time() - started, new_total, refreshed, gone, len(ordered)))
    log('Files: %s / %s / %s' % (txt_file, html_file, data_file))


if __name__ == '__main__':
    main()