import datetime as dt
import subprocess


def git(*args, check=True):
    return subprocess.run(["git", *args], check=check)


git("config", "user.name", "giungla-bot")
git("config", "user.email", "giungla-bot@users.noreply.github.com")
git("add", "data/storico.json")
if git("diff", "--cached", "--quiet", check=False).returncode:
    git("commit", "-m", f"Storico prezzi {dt.date.today():%Y-%m-%d}")
    git("pull", "--rebase", "origin", "main")
    git("push", "origin", "HEAD:main")
