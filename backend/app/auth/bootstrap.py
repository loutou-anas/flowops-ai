"""Run locally inside API container. No public account-management endpoint."""
import argparse
import secrets
from .repository import AccountRepository
from .security import hash_password, secret

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--reset",choices=["admin","operator","reviewer"])
    args=parser.parse_args()
    secret()
    repo=AccountRepository()
    names=[args.reset] if args.reset else ["admin","operator","reviewer"]
    for username in names:
        password=secrets.token_urlsafe(24)
        if args.reset:
            row=repo.reset(username,hash_password(password))
            if not row:
                raise SystemExit("Account missing or inactive; no password changed.")
        else:
            row=repo.create(username,username,hash_password(password))
        if row:
            print(f"{username}: {password}")
        else:
            print(f"{username}: already exists; password unchanged.")
    print("Store new passwords securely. Do not paste credentials into chat or commit them.")

if __name__=="__main__":
    main()
