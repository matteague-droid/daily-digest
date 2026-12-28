# Sends every encrypted message waiting in outbox/ via SMTP, then removes it.
# One message failing does not stop the others: it stays in outbox/ for the next run, and this run ends in error.
# send.py --claim (run and pushed before sending) counts the tries, and after 3 moves a message to outbox/failed/,
# so nothing is retried for ever.
import os, json, glob, subprocess, smtplib, ssl, sys, time, mimetypes
from email.message import EmailMessage
TRIES='outbox/.tries.json'
tries=json.load(open(TRIES)) if os.path.exists(TRIES) else {}
def save():
    if tries: json.dump(tries,open(TRIES,'w'))
    elif os.path.exists(TRIES): os.remove(TRIES)
if '--claim' in sys.argv:
    for p in sorted(glob.glob('outbox/*.json.enc')):
        k=os.path.basename(p)[:-len('.json.enc')]
        if tries.get(k,0)>=3:
            os.makedirs('outbox/failed',exist_ok=True); tries.pop(k); print('::error::Gave up on',k,'after 3 tries')
            for f in glob.glob(f'outbox/{k}.*'): os.replace(f,'outbox/failed/'+os.path.basename(f))
        else: tries[k]=tries.get(k,0)+1
    save(); sys.exit()
def dec(p):
    return subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-pass','env:DIGEST_KEY','-in',p],capture_output=True,check=True).stdout
user=os.environ['SMTP_USER']
sender=os.environ.get('SMTP_FROM') or user
host=os.environ.get('SMTP_HOST') or 'smtp.mail.me.com'
def send(p):
    m=json.loads(dec(p))
    msg=EmailMessage()
    msg['From']=f"{m.get('from_name','Matt Teague')} <{sender}>"
    msg['To']=', '.join(m['to']); msg['Subject']=m['subject']
    msg.set_content(m['text']); msg.add_alternative(m['html'],subtype='html')
    done=[p]
    for a in m.get('attachments',[]):
        f='outbox/'+a['file']; t=(mimetypes.guess_type(a['filename'])[0] or 'application/octet-stream').split('/')
        msg.add_attachment(dec(f),maintype=t[0],subtype=t[1],filename=a['filename']); done.append(f)
    for attempt in range(5):
        try:
            with smtplib.SMTP(host,587,timeout=60) as s:
                s.starttls(context=ssl.create_default_context()); s.login(user,os.environ['SMTP_PASS']); s.send_message(msg)
            break
        except (smtplib.SMTPResponseException) as e:
            if 400 <= e.smtp_code < 500 and attempt < 4: print('temporary refusal, retrying', e.smtp_code); time.sleep(30)
            else: raise
    for f in done: os.remove(f)
    tries.pop(os.path.basename(p)[:-len('.json.enc')],None); save()
    print('sent',p)
failed=[]
for p in sorted(glob.glob('outbox/*.json.enc')):
    try: send(p)
    except Exception as e: failed.append(p); print('::error::Not sent:',p,type(e).__name__)
if failed: sys.exit(1)
