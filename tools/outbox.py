# Usage: DIGEST_KEY=... python3 outbox.py REPO_DIR ID message.json
# message.json: {"to":[...],"subject":"...","html_file":"...","text_file":"...","from_name":"Matt Teague",
#                "attachments":[{"path":"/abs/file.pdf","filename":"2026-11-27 Daily Digest 01.pdf"}]}
import sys, json, subprocess, os
repo, mid, spec = sys.argv[1], sys.argv[2], json.load(open(sys.argv[3]))
out = os.path.join(repo, 'outbox'); os.makedirs(out, exist_ok=True)
def enc(data, dest):
    subprocess.run(['openssl','enc','-aes-256-cbc','-salt','-pbkdf2','-iter','200000','-pass','env:DIGEST_KEY','-out',dest],input=data,check=True)
msg = {'to':spec['to'],'subject':spec['subject'],'from_name':spec.get('from_name','Matt Teague'),
       'html':open(spec['html_file'],encoding='utf8').read(),'text':open(spec['text_file'],encoding='utf8').read(),'attachments':[]}
for i,a in enumerate(spec.get('attachments',[])):
    f=f'{mid}.a{i}.enc'; enc(open(a['path'],'rb').read(), os.path.join(out,f)); msg['attachments'].append({'file':f,'filename':a['filename']})
enc(json.dumps(msg).encode(), os.path.join(out, mid+'.json.enc'))
print(os.path.join('outbox', mid+'.json.enc'))
