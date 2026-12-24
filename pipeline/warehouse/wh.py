"""The warehouse connection: SQL Server through pyodbc (ODBC Driver 18).

The warehouse is a SQL Server database named by MSSQL_DATABASE (default skillsgap). In CI it runs as a service container
(mcr.microsoft.com/mssql/server, Developer edition); on a laptop any SQL Server works, for example
docker run -e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD=... -p 1433:1433 mcr.microsoft.com/mssql/server:2022-CU28-ubuntu-22.04
Settings come from the environment: MSSQL_HOST (localhost), MSSQL_PORT (1433), MSSQL_SA_PASSWORD (required), MSSQL_DATABASE.
The warehouse is SQL Server, and only the warehouse: the raw store (data/raw.db, verbatim API responses) is a local file
on the runner that never enters the repo.

Conn wraps a pyodbc connection with the small API the notebooks use: execute (results are read completely, so a second
statement never meets an open result on the same connection), executemany, bulk, script (batches separated by GO),
commit, rollback, close. Float NaN and numpy scalars are sent as NULL and plain Python numbers.
"""
import sys as _sys, pathlib as _pathlib
_PIPE = _pathlib.Path(__file__).resolve().parents[1]
for _d in ('collect', 'warehouse', 'model', 'docs', 'site', 'ops'):
    _p = str(_PIPE / _d)
    if _p not in _sys.path:
        _sys.path.insert(0, _p)
import math, os, re, sys, time
import pyodbc

HOST = os.environ.get('MSSQL_HOST', 'localhost')
PORT = os.environ.get('MSSQL_PORT', '1433')
DB = os.environ.get('MSSQL_DATABASE', 'skillsgap')
DRIVER = os.environ.get('MSSQL_DRIVER', 'ODBC Driver 18 for SQL Server')
# binary collation: comparisons and sorting are exact and case sensitive, the same byte comparison the raw store gives (BINARY)
COLLATION = 'Latin1_General_100_BIN2'


def _conn_str(db):
    pwd = os.environ['MSSQL_SA_PASSWORD'].replace('}', '}}')
    return (f'DRIVER={{{DRIVER}}};SERVER={HOST},{PORT};DATABASE={db};UID=sa;PWD={{{pwd}}};'
            'Encrypt=yes;TrustServerCertificate=yes;Connection Timeout=30')


def _clean(v):
    if isinstance(v, float) and math.isnan(v):
        return None
    if isinstance(v, bool):
        return int(v)
    if hasattr(v, 'item') and not isinstance(v, (str, bytes)):  # numpy scalar
        return _clean(v.item())
    return v


def _row(p):
    return tuple(_clean(v) for v in p)


class Result:
    def __init__(self, rows, description):
        self.rows, self.description, self._i = rows, description, 0

    def fetchall(self):
        r, self._i = self.rows[self._i:], len(self.rows)
        return r

    def fetchone(self):
        if self._i >= len(self.rows):
            return None
        self._i += 1
        return self.rows[self._i - 1]

    def __iter__(self):
        return iter(self.fetchall())


class Conn:
    def __init__(self, c):
        self.c = c

    def execute(self, sql, params=()):
        cur = self.c.cursor()
        try:
            if params:
                cur.execute(sql, _row(params))
            else:
                cur.execute(sql)
            if cur.description:
                return Result([tuple(r) for r in cur.fetchall()], cur.description)
            return Result([], None)
        finally:
            cur.close()

    def executemany(self, sql, rows):
        cur = self.c.cursor()
        try:
            cur.executemany(sql, [_row(r) for r in rows])
        finally:
            cur.close()

    def bulk(self, sql, rows):
        """Insert many short rows with pyodbc's array binding; fall back to row by row when the driver refuses it."""
        rows = [_row(r) for r in rows]
        if not rows:
            return
        cur = self.c.cursor()
        try:
            cur.fast_executemany = True
            cur.executemany(sql, rows)
        except pyodbc.Error as e:
            self.c.rollback()
            print(f'bulk insert fell back to row-by-row ({str(e)[:120]})', flush=True)
            cur2 = self.c.cursor()
            cur2.fast_executemany = False
            cur2.executemany(sql, rows)
            cur2.close()
        finally:
            cur.close()

    def script(self, text):
        """Run a T-SQL file whose batches are separated by lines that hold only GO."""
        for batch in re.split(r'^\s*GO\s*$', text, flags=re.M | re.I):
            if re.sub(r'--.*', '', batch).strip():
                self.execute(batch)
        self.commit()

    def commit(self):
        self.c.commit()

    def rollback(self):
        self.c.rollback()

    def close(self):
        self.c.close()


def connect(db=None):
    return Conn(pyodbc.connect(_conn_str(db or DB), autocommit=False))


def reset():
    """Drop and recreate the warehouse database (a run rebuilds it from the raw store), then connect to it."""
    m = pyodbc.connect(_conn_str('master'), autocommit=True)
    cur = m.cursor()
    cur.execute(f"if db_id(N'{DB}') is not null begin alter database [{DB}] set single_user with rollback immediate; drop database [{DB}]; end")
    cur.execute(f'create database [{DB}] collate {COLLATION}')
    cur.execute(f'alter database [{DB}] set recovery simple')
    cur.close(); m.close()
    return connect()


def df(w, sql, params=()):
    import pandas as pd
    r = w.execute(sql, params)
    return pd.DataFrame.from_records(r.rows, columns=[d[0] for d in r.description])


def wait(timeout=180, attempt=5):
    """Block until the server accepts a login; exit code 1 on timeout. Each attempt is bounded by `attempt` seconds: a
    TCP handshake that never completes used to block a single pyodbc.connect for tens of minutes, so the 180-second budget
    bounded the gaps between attempts and not the attempts themselves (a run on 6 Dec sat here for 29 minutes)."""
    end, last = time.time() + timeout, None
    while time.time() < end:
        try:
            c = pyodbc.connect(_conn_str('master'), autocommit=True, timeout=attempt)
            v = c.cursor().execute('select @@version').fetchone()[0].splitlines()[0]
            c.close()
            print('SQL Server ready:', v, flush=True)
            return 0
        except Exception as e:
            last = e
            time.sleep(3)
    print('SQL Server not ready:', last, flush=True)
    return 1


if __name__ == '__main__':
    if sys.argv[1:] == ['wait']:
        sys.exit(wait())
    print(__doc__)
