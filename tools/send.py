# Sends every encrypted message waiting in outbox/ via SMTP, then removes it.
import os, json, glob, subprocess, smtplib, ssl, mimetypes
from email.message import EmailMessage
def dec(p):
    return subprocess.run(['openssl','enc','-d','-aes-256-cbc','-pbkdf2','-iter','200000','-pass','env:DIGEST_KEY','-in',p],capture_output=True,check=True).stdout
user=os.environ['SMTP_USER']
for p in sorted(glob.glob('outbox/*.json.enc')):
    m=json.loads(dec(p))
    msg=EmailMessage()
    msg['From']=f"{m.get('from_name','Matt Teague')} <{user}>"
    msg['To']=', '.join(m['to']); msg['Subject']=m['subject']
    msg.set_content(m['text']); msg.add_alternative(m['html'],subtype='html')
    done=[p]
    for a in m.get('attachments',[]):
        f='outbox/'+a['file']; t=(mimetypes.guess_type(a['filename'])[0] or 'application/octet-stream').split('/')
        msg.add_attachment(dec(f),maintype=t[0],subtype=t[1],filename=a['filename']); done.append(f)
    with smtplib.SMTP_SSL('smtp.gmail.com',465,context=ssl.create_default_context()) as s:
        s.login(user,os.environ['SMTP_PASS']); s.send_message(msg)
    for f in done: os.remove(f)
    print('sent',p)
