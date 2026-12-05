"""Aplicação explícita e versionada das migrations do schema compartilhado."""
import hashlib
import re
from pathlib import Path

from .database import DataBase
from ..config.read_config import ReadConfig

MIGRATIONS = Path(__file__).with_name('migrations')
LEDGER = 'recado_rapido_schema_migrations'


def apply_migrations(database=None):
    database = database or DataBase(ReadConfig.yaml_to_dict() or {})
    files = sorted(MIGRATIONS.glob('*.sql'))
    applied = []
    with database.transaction() as connection:
        _apply_locked(connection, files, applied)
    return applied


def _apply_locked(connection, files, applied):
    with connection.cursor() as cursor:
        _acquire_lock(cursor)
        try:
            _create_ledger(cursor)
            _run_files(connection, cursor, files, applied)
        finally:
            cursor.execute('SELECT RELEASE_LOCK(%s)', ('recado_rapido_migrations',))


def _acquire_lock(cursor):
    cursor.execute('SELECT GET_LOCK(%s, %s) AS locked', ('recado_rapido_migrations', 30))
    row = cursor.fetchone()
    if not row or row.get('locked') != 1:
        raise RuntimeError('Não foi possível bloquear a execução das migrations.')


def _run_files(connection, cursor, files, applied):
    for path in files:
        if _apply_file(cursor, path):
            connection.commit()
            applied.append(path.name)
            print(f'Migration aplicada ou reparada: {path.name}')


def _create_ledger(cursor):
    cursor.execute(f"""CREATE TABLE IF NOT EXISTS `{LEDGER}` (
        version VARCHAR(255) PRIMARY KEY, checksum CHAR(64) NOT NULL,
        applied_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""")


def _apply_file(cursor, path):
    sql = path.read_text(encoding='utf-8-sig').strip().rstrip(';')
    checksum = hashlib.sha256(sql.encode('utf-8')).hexdigest()
    cursor.execute(f'SELECT checksum FROM `{LEDGER}` WHERE version=%s', (path.name,))
    existing = cursor.fetchone()
    if existing:
        _validate_checksum(path, existing['checksum'], checksum)
        return _repair_missing_table(cursor, sql)
    if not _column_exists(cursor, sql):
        cursor.execute(sql)
    cursor.execute(f'INSERT INTO `{LEDGER}` (version, checksum) VALUES (%s, %s)', (path.name, checksum))
    return True


def _repair_missing_table(cursor, sql):
    table = _created_table(sql)
    if table is None or _table_exists(cursor, table):
        return False
    cursor.execute(sql)
    return True


def _created_table(sql):
    match = re.match(r'\s*CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+`?(\w+)`?', sql, re.IGNORECASE)
    return match.group(1) if match else None


def _table_exists(cursor, table):
    cursor.execute("""SELECT 1 FROM information_schema.tables
        WHERE table_schema=DATABASE() AND table_name=%s""", (table,))
    return cursor.fetchone() is not None


def _validate_checksum(path, existing, current):
    if existing != current:
        raise RuntimeError(f'Migration aplicada {path.name} foi alterada; crie outra migration.')


def _column_exists(cursor, sql):
    match = re.match(r'ALTER TABLE `?(\w+)`? ADD COLUMN `?(\w+)`?', sql, re.IGNORECASE)
    if not match:
        return False
    cursor.execute("""SELECT 1 FROM information_schema.columns
        WHERE table_schema=DATABASE() AND table_name=%s AND column_name=%s""", match.groups())
    return cursor.fetchone() is not None


if __name__ == '__main__':
    print('\n'.join(apply_migrations()))
