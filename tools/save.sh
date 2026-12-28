#!/bin/bash
# usage: save.sh "message" path...   Commits the paths and pushes, trying again if another job pushed first.
set -e
git config user.name "digest-bot"
git config user.email "digest-bot@users.noreply.github.com"
msg=$1; shift
git add -A "$@"
git diff --cached --quiet && exit 0
git commit -q -m "$msg"
for i in 1 2 3 4 5; do
  if git pull -q --rebase --autostash && git push -q; then exit 0; fi
  git rebase --abort 2>/dev/null || true
  sleep $((i * ${SAVE_WAIT:-4}))
done
echo "::error::Could not save to GitHub: $msg"; exit 1
