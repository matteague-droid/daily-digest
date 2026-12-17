# Publishes approved ASHA Heartbeat stories and posts to Instagram at their set time.
# Matt approved this set-up on 17 Dec 2026. Only items marked "approved" in social/queue.json are ever posted.
#   python3 tools/social.py check   tests the key and shows which account it opens. Posts nothing.
#   python3 tools/social.py run     posts whatever is due.
import json, os, subprocess, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
TOKEN = os.environ.get('IG_TOKEN', '').strip(); ACCOUNT = 'asha.tuscany'; V = 'v24.0'
HOST = os.environ.get('IG_HOST') or ('https://graph.instagram.com' if TOKEN.startswith('IG') else 'https://graph.facebook.com')
SITE = os.environ.get('SITE', 'https://matteague-droid.github.io/daily-digest/'); Q = 'social/queue.json'
LATE = timedelta(hours=6)   # older than this is skipped, never posted late
WAIT = float(os.environ.get('WAIT', '10'))

def api(method, path, **p):
    data = urllib.parse.urlencode(p).encode(); url = f'{HOST}/{V}/{path}'
    req = urllib.request.Request(url + ('?' + data.decode() if method == 'GET' else ''), data=data if method == 'POST' else None, method=method, headers={'Authorization': f'Bearer {TOKEN}'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        try: m = json.load(e)['error']; msg = f"{m.get('message')} (code {m.get('code')}/{m.get('error_subcode')})"
        except Exception: msg = f'HTTP {e.code}'
        raise RuntimeError(msg.replace(TOKEN, '***')) from None

def account():
    """The key must open asha.tuscany and nothing else is accepted."""
    if not TOKEN: sys.exit('No IG_TOKEN secret has been saved yet.')
    if 'instagram' in HOST or TOKEN.startswith('IG'):
        me = api('GET', 'me', fields='user_id,username'); uid, name = me.get('user_id') or me.get('id'), me.get('username')
    else:
        found = []
        me = api('GET', 'me', fields='id,name')
        try: found.append(api('GET', 'me', fields='instagram_business_account{id,username}').get('instagram_business_account'))
        except RuntimeError: pass
        if not any(found):
            for page in api('GET', 'me/accounts', fields='instagram_business_account{id,username}', limit=100).get('data', []): found.append(page.get('instagram_business_account'))
        hit = [f for f in found if f and f.get('username') == ACCOUNT]
        uid, name = (hit[0]['id'], hit[0]['username']) if hit else (None, ', '.join(f['username'] for f in found if f) or 'no Instagram account')
    if name != ACCOUNT or not uid: sys.exit(f'This key opens {name}, not {ACCOUNT}. Nothing was posted.')
    return uid

def ready(cid):
    for _ in range(60):
        s = api('GET', cid, fields='status_code,status')
        if s.get('status_code') == 'FINISHED': return
        if s.get('status_code') in ('ERROR', 'EXPIRED'): raise RuntimeError(f"Instagram could not use the file: {s.get('status')}")
        time.sleep(WAIT)
    raise RuntimeError('Instagram took too long to process the file')

def url(f):
    u = SITE + urllib.parse.quote(f)
    for _ in range(30):     # wait for the website to finish updating
        try:
            with urllib.request.urlopen(urllib.request.Request(u, method='HEAD'), timeout=30) as r:
                if r.status == 200: return u
        except Exception: pass
        time.sleep(WAIT)
    raise RuntimeError(f'File is not on the website: {f}')

def post(uid, it):
    def box(**p): cid = api('POST', f'{uid}/media', **p)['id']; ready(cid); return cid
    def media(f): return {'video_url' if f.endswith('.mp4') else 'image_url': url(f)}
    fs = it['files']
    if it['kind'] == 'story':
        if len(fs) != 1: raise RuntimeError('A story needs exactly one file')
        cid = box(media_type='STORIES', **media(fs[0]))
    elif len(fs) == 1: cid = box(caption=it['caption'], **media(fs[0]))
    else: cid = box(media_type='CAROUSEL', caption=it['caption'], children=','.join(box(is_carousel_item='true', **media(f)) for f in fs))
    return api('POST', f'{uid}/media_publish', creation_id=cid)['id']

def git(*a): return subprocess.run(['git', *a], check=True, capture_output=True, text=True).stdout
def save(q, why):
    """Record progress straight away, so a crash can never lead to posting twice."""
    json.dump(q, open(Q, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    if os.environ.get('NO_GIT'): return
    git('add', Q); git('commit', '-m', why)
    for i in range(6):
        try: git('pull', '--rebase', '--autostash'); git('push'); return
        except subprocess.CalledProcessError as e: err = e.stderr; time.sleep(3 + i * 3)
    raise SystemExit(f'Could not save progress, so nothing more will be posted: {err}')

def main():
    if sys.argv[1:] == ['check']:
        print(f'Key works. Connected to {ACCOUNT} (id {account()}). Nothing was posted.')
        try:        # when the key stops working, and whether it may post. The key itself is never shown.
            d = api('GET', 'debug_token', input_token=TOKEN)['data']; day = lambda s: datetime.fromtimestamp(s, timezone.utc).strftime('%d %b %Y %H:%M UTC') if s else 'never'
            print(f"Key type: {d.get('type')}. Expires: {day(d.get('expires_at'))}. Access to data ends: {day(d.get('data_access_expires_at'))}. Can post: {'yes' if 'instagram_content_publish' in d.get('scopes', []) else 'NO'}.")
        except (RuntimeError, KeyError) as e: print('Could not read when the key expires:', e)
        try:        # what is on the account now, to settle any "check by hand" item
            u = account()
            for s in api('GET', f'{u}/stories', fields='id,timestamp').get('data', []): print('Live story:', s['id'], s.get('timestamp'))
            for m in api('GET', f'{u}/media', fields='id,permalink,timestamp', limit=3).get('data', []): print('Recent post:', m['id'], m.get('timestamp'), m.get('permalink'))
        except RuntimeError as e: print('Could not list what is live:', e)
        return
    q = json.load(open(Q, encoding='utf-8')); now = datetime.now(timezone.utc); bad = []
    for it in q['items']:
        if it['status'] == 'posting': it['status'] = 'check by hand'; it['note'] = 'Stopped part way. Look on Instagram before trying again.'; save(q, f"Social: check {it['id']}"); bad.append(it['id'])
    due = [it for it in q['items'] if it['status'] == 'approved' and datetime.fromisoformat(it['at']) <= now]
    if not due: print('Nothing is due.')
    else:
        uid = account()
        for it in sorted(due, key=lambda i: (i['at'], i['id'])):
            if now - datetime.fromisoformat(it['at']) > LATE: it['status'] = 'missed'; save(q, f"Social: missed {it['id']}"); bad.append(it['id']); continue
            it['status'] = 'posting'; save(q, f"Social: posting {it['id']}")
            try: it['posted_id'] = post(uid, it); it['status'] = 'posted'; it['posted_at'] = datetime.now(timezone.utc).isoformat(timespec='seconds'); print('Posted', it['id'])
            except RuntimeError as e: it['status'] = 'failed'; it['note'] = str(e)[:300]; bad.append(it['id']); print('Failed', it['id'], it['note'])
            save(q, f"Social: {it['status']} {it['id']}")
    if bad: sys.exit('Needs attention: ' + ', '.join(bad))   # a red run makes GitHub email Matt
if __name__ == '__main__': main()
