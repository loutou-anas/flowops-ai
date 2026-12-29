from uuid import UUID, uuid4
from ..db import connection

class AccountRepository:
    def by_name(self, username: str):
        with connection() as conn:
            return conn.execute("SELECT id,username,role,active,password_hash,token_version FROM accounts WHERE username=%s",(username,)).fetchone()

    def by_id(self, account_id: UUID):
        with connection() as conn:
            return conn.execute("SELECT id,username,role,active,token_version FROM accounts WHERE id=%s",(account_id,)).fetchone()

    def create(self, username, role, password_hash):
        with connection() as conn:
            return conn.execute(
                """INSERT INTO accounts(id,username,role,password_hash)
                VALUES (%s,%s,%s,%s) ON CONFLICT (username) DO NOTHING
                RETURNING id,username,role,active""",(uuid4(),username,role,password_hash),
            ).fetchone()

    def reset(self, username, password_hash):
        with connection() as conn:
            return conn.execute(
                """UPDATE accounts SET password_hash=%s,token_version=token_version+1
                WHERE username=%s AND active RETURNING id,username,role,active""",
                (password_hash,username),
            ).fetchone()

    def disable(self, account_id):
        with connection() as conn:
            conn.execute("UPDATE accounts SET active=false,token_version=token_version+1 WHERE id=%s",(account_id,))

def get_accounts():
    return AccountRepository()
