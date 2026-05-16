from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Iterable, Optional

from flask import g, current_app


def get_db() -> sqlite3.Connection:
    # Conexão do SQLite vinculada à requisição atual.
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


def close_db(_exc: Optional[BaseException] = None) -> None:
    db = g.pop('db', None)
    if db is not None:
        db.close()


def query_db(query: str, args: Iterable = (), one: bool = False):
    cur = get_db().execute(query, tuple(args))
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute_db(query: str, args: Iterable = ()) -> int:
    db = get_db()
    cur = db.execute(query, tuple(args))
    db.commit()
    return cur.lastrowid


def init_db(app) -> None:
    # Cria as tabelas e insere um admin padrão na primeira execução.
    db_path = Path(app.config['DATABASE'])
    db_path.parent.mkdir(parents=True, exist_ok=True)

    schema_path = Path(app.root_path) / 'schema.sql'
    with app.app_context():
        db = sqlite3.connect(app.config['DATABASE'])
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys = ON')
        with open(schema_path, 'r', encoding='utf-8') as f:
            db.executescript(f.read())

        # Usuário inicial para facilitar os testes no laboratório.
        admin = db.execute('SELECT id FROM users WHERE email = ?', ('admin@barbearia.local',)).fetchone()
        if admin is None:
            from werkzeug.security import generate_password_hash
            db.execute(
                'INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)',
                ('Administrador', 'admin@barbearia.local', generate_password_hash('Admin@123'), 'admin')
            )

        db.commit()
        db.close()
