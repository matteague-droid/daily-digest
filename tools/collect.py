# Matt approved (28 Nov 2026): collects digest parcels emailed to his iCloud (subject "digest-outbox",
# from matt@teague.design only), publishes the locked page and queues the encrypted email for send.py,
# then deletes that parcel. No other message is read or touched.
import imaplib, email, os, re, datetime, sys
# Christmas morning (Matt, 24 Dec 2026): Mum's (j), Dad's (d) and Bex's (b) first issues arrive at 08:00 UK on 25 Dec 2026.
# Their parcels are left untouched in the mailbox until then; Matt's and Leticia's go as normal.
_now=datetime.datetime.utcnow()
HOLD=set('bjd') if (_now.date()==datetime.date(2026,12,25) and _now.hour<8) else set()
user=os.environ['SMTP_USER']; pw=os.environ['SMTP_PASS']
M=imaplib.IMAP4_SSL('imap.mail.me.com',993); M.login(user,pw)
got=0
for box in ['INBOX','Junk']:
    if M.select(box)[0]!='OK': continue
    typ,data=M.search(None,'FROM','"matt@teague.design"','SUBJECT','"digest-outbox"')
    for num in (data[0].split() if data and data[0] else []):
        typ,d=M.fetch(num,'(BODY.PEEK[])')
        raw=next((x[1] for x in (d or []) if isinstance(x,tuple) and len(x)>1 and isinstance(x[1],(bytes,bytearray))),None)
        if raw is None: print('Skipping unreadable message',num); continue
        msg=email.message_from_bytes(raw)
        if 'digest-outbox' not in (msg.get('Subject') or ''): continue
        _m=re.search(r'digest-outbox \d{4}-\d{2}-\d{2}-([a-z]+)',msg.get('Subject') or '')
        if _m and _m.group(1)[:1] in HOLD:
            print('Holding',msg.get('Subject'),'until 08:00 UK'); continue
        for part in msg.walk():
            fn=part.get_filename()
            if not fn: continue
            body=part.get_payload(decode=True)
            m=re.fullmatch(r'([mlbjd])-(\d{4}-\d{2}-\d{2})\.html',fn)
            if m:
                os.makedirs(m.group(1),exist_ok=True); open(f'{m.group(1)}/{m.group(2)}.html','wb').write(body)
                try:  # readlog: note that this issue was published (Matt, 20 Dec 2026)
                    import urllib.request, urllib.parse, json, datetime
                    d=json.dumps({'ev':'published','r':m.group(1),'i':m.group(2),'at':datetime.datetime.utcnow().isoformat()+'Z'})
                    urllib.request.urlopen('https://docs.google.com/forms/d/e/1FAIpQLSehSYrUfZs00ScVxMLh3NGmGUBga5aIpU2v3jEb4l_lLgbuvQ/formResponse',urllib.parse.urlencode({'entry.45350057':d}).encode(),timeout=15)
                except Exception as e: print('readlog note failed',e)
            elif re.fullmatch(r'q-([mb])\.html',fn):  # Saved quotes page, already locked (Matt, 26 Dec 2026)
                os.makedirs('q',exist_ok=True); open('q/'+fn[2]+'.html','wb').write(body)
            elif re.fullmatch(r'[\w.-]+\.enc',fn):
                os.makedirs('outbox',exist_ok=True); open('outbox/'+fn,'wb').write(body)
        M.store(num,'+FLAGS','\\Deleted'); got+=1
    M.expunge()
M.logout(); print('parcels',got)
with open(os.environ.get('GITHUB_OUTPUT','/dev/null'),'a') as f: f.write(f'parcels={got}\n')
