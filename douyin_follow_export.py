#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Douyin (抖音) follow-list exporter.

DON'T EDIT: pure stdlib + py-mini-racer. Outputs <prefix>.txt (homepage URLs, one per line, ready for DouK-Downloader batch paste), <prefix>.html (avatar wall), <prefix>.json (data store).

Already-exported people are never duplicated: entries already in <prefix>.json stay untouched; only NEW sec_uids are appended each run. Existing txt/html are regenerated from the merged data so they always match the JSON.

Dependency: Python 3.9+ and py-mini-racer (pip install py-mini-racer).
"""

import argparse, json, os, sys, time, urllib.parse, urllib.request

try:
    from py_mini_racer import py_mini_racer as pm
except ImportError:
    sys.exit('Missing dependency: run `pip install py-mini-racer` first.')

API_HOST = 'https://www-hj.douyin.com'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36'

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


def log(msg):
    # ASCII console output: friendly to Windows cmd codepages
    print(msg, flush=True)


def build_bundle(js_dir):
    parts = [STUB]
    for name in JS_FILES:
        with open(os.path.join(js_dir, name), encoding='utf-8') as fh:
            parts.append(fh.read())
    return ';\n'.join(parts)


def sign(bundle, cookie, qs):
    callline = ("var fn=(typeof generate_a_bogus==='function')?generate_a_bogus:(window.generate_a_bogus||globalThis.generate_a_bogus);return fn(" + json.dumps(qs) + ',' + json.dumps(UA) + ',' + json.dumps(cookie) + ');')
    big = bundle + ';\n' + callline
    engine = pm.MiniRacer()
    return engine.eval('Function(' + json.dumps(big) + ')()', timeout=30)


def get(bundle, cookie, path, qs):
    url = API_HOST + path + '?' + qs + '&a_bogus=' + urllib.parse.quote(str(sign(bundle, cookie, qs)))
    headers = {'cookie': cookie, 'user-agent': UA, 'referer': 'https://www.douyin.com/',
               'accept': 'application/json, text/plain, */*'}
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            body = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'ignore')
            data = json.loads(body)
        except Exception:
            time.sleep(2.0 * (attempt + 1))
            continue
        if data.get('status_code') == 0:
            return data
        log('  API status_code=%s (%s), retry in %ss' % (data.get('status_code'), data.get('status_msg') or data.get('message') or '?', 3 * (attempt + 1)))
        time.sleep(3.0 * (attempt + 1))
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


def esc(s):
    s = str(s)
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def main():
    ap = argparse.ArgumentParser(description='Export your Douyin follow list.')
    ap.add_argument('--cookie', help='full Cookie header string')
    ap.add_argument('--cookie-file', help='file containing the Cookie header')
    ap.add_argument('--sec-uid', help='optional: whose follow list (defaults to the Cookie account)')
    ap.add_argument('--out-prefix', default='followed', help='output prefix (default: followed)')
    ap.add_argument('--js-dir', default=None, help='folder holding the signing JS (default: ./js)')
    ap.add_argument('--pages', type=int, default=0, help='max pages (0 = until the end)')
    ap.add_argument('--delay', type=float, default=1.0, help='seconds between pages (default 1.0)')
    ap.add_argument('--split', type=int, default=0, help='also write chunked txt files, N URLs each (0 = off)')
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

    offset = 0
    pages = 0
    new_total = 0
    dup_batches = 0
    while True:
        qs = (BASIC + '&sec_user_id=' + urllib.parse.quote(sec_uid)
              + '&offset=' + str(offset) + '&min_time=0&max_time=0&count=20'
              + '&source_type=4&gps_access=0&address_book_access=0&is_top=1')
        data = get(bundle, cookie, '/aweme/v1/web/user/following/list/', qs)
        if data is None:
            log('Stopping: page at offset %s failed after retries.' % offset)
            break
        arr = data.get('followings') or []
        if not arr:
            log('Stopping: empty batch at offset %s.' % offset)
            break
        new_here = 0
        for item in arr:
            key = item.get('sec_uid')
            if not key or key in known:
                continue
            known.add(key)
            new_here += 1
            merged.append({
                'sec_uid': key,
                'nickname': item.get('nickname') or '',
                'avatar': ((item.get('avatar_thumb') or {}).get('url_list') or [''])[0],
            })
        new_total += new_here
        pages += 1
        log('page %d (offset %d): %d fetched, %d new (total %d).' % (pages, offset, len(arr), new_here, len(merged)))
        if not data.get('has_more'):
            log('Server reports has_more=false; reached the end.')
            break
        offset = data.get('offset') if isinstance(data.get('offset'), int) else offset + len(arr)
        if args.pages and pages >= args.pages:
            log('Reached --pages limit (%d); stopping early.' % args.pages)
            break
        if new_here == 0:
            dup_batches += 1
            if dup_batches >= 2:
                log('Stopping: batch fully duplicated twice in a row.')
                break
        else:
            dup_batches = 0
        time.sleep(max(0.3, args.delay))

    if not merged:
        sys.exit('Nothing exported.')

    with open(txt_file, 'w', encoding='utf-8') as fh:
        for rec in merged:
            fh.write('https://www.douyin.com/user/' + rec['sec_uid'] + '\n')
    with open(data_file, 'w', encoding='utf-8') as fh:
        json.dump(merged, fh, ensure_ascii=False, indent=1)

    if args.split and args.split > 0:
        urls = ['https://www.douyin.com/user/' + rec['sec_uid'] for rec in merged]
        n = 0
        for i in range(0, len(urls), args.split):
            n += 1
            name = '%s_part%02d.txt' % (args.out_prefix, n)
            with open(name, 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(urls[i:i + args.split]) + '\n')
        log('Split: wrote %d chunk files of up to %d URLs each (see %s_partNN.txt).' % (n, args.split, args.out_prefix))

    html = ['<!doctype html>\n<html lang="zh-Hant">\n<head>\n<meta charset="utf-8">\n<title>Douyin Following - Avatar Wall</title>\n<style>',
            'body{font-family:\'Segoe UI\',\'Microsoft JhengHei\',sans-serif;background:#f5f6f8;margin:0;padding:20px}',
            'h1{font-size:20px;margin:6px 4px 16px}',
            '.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}',
            '.card{background:#fff;border-radius:12px;padding:14px 10px;text-align:center;text-decoration:none;color:#222;box-shadow:0 1px 4px rgba(0,0,0,.08);display:flex;flex-direction:column;align-items:center;gap:8px;min-height:170px}',
            '.card:hover{box-shadow:0 3px 10px rgba(0,0,0,.18)}',
            '.card img{width:72px;height:72px;border-radius:50%;background:#eee;object-fit:cover}',
            '.name{font-size:13px;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
            '</style>\n</head>\n<body>\n<h1>Douyin Following - Avatar Wall (', str(len(merged)), 'cards, click to open the homepage)</h1>\n<div class="grid">\n']
    for rec in merged:
        html.append('<a class="card" href="https://www.douyin.com/user/' + esc(rec['sec_uid']) + '\" target="_blank\"><img loading=\"lazy\" src=\"' + esc(rec.get('avatar', '')) + '\" alt=\"\"><div class="name">' + esc(rec.get('nickname') or '(unnamed)') + '</div></a>\n')
    html.append('</div>\n</body>\n</html>\n')
    with open(html_file, 'w', encoding='utf-8') as fh:
        fh.write(''.join(html))

    log('DONE. %d pages fetched, %d new entries appended, %d total unique.' % (pages, new_total, len(merged)))
    log('Files: %s / %s / %s' % (txt_file, html_file, data_file))


if __name__ == '__main__':
    main()