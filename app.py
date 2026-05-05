from flask import Flask, request, jsonify, render_template
import sqlite3
import os
import json
from datetime import datetime

app = Flask(__name__)
DB_PATH = os.path.join(os.path.dirname(__file__), 'what2eat.db')


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            created_at TEXT
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS restaurants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            name TEXT NOT NULL,
            category TEXT,
            distance TEXT,
            budget TEXT,
            rating INTEGER DEFAULT 3,
            created_at TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT NOT NULL,
            restaurant_id INTEGER,
            restaurant_name TEXT,
            chosen_at TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    c.execute('''
        CREATE TABLE IF NOT EXISTS custom_categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    ''')
    conn.commit()
    conn.close()


init_db()


# ── API: 用户登录/注册 ──────────────────────────────────────────────────
@app.route('/api/user/<user_id>', methods=['GET'])
def get_or_create_user(user_id):
    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    if user:
        restaurants = conn.execute(
            'SELECT * FROM restaurants WHERE user_id=? ORDER BY created_at DESC', (user_id,)
        ).fetchall()
        conn.close()
        return jsonify({
            'exists': True,
            'user_id': user_id,
            'restaurants': [dict(r) for r in restaurants]
        })
    else:
        conn.execute('INSERT INTO users (id, created_at) VALUES (?,?)',
                     (user_id, datetime.now().isoformat()))
        conn.commit()
        conn.close()
        return jsonify({'exists': False, 'user_id': user_id, 'restaurants': []})


# ── API: 餐厅 CRUD ─────────────────────────────────────────────────────
@app.route('/api/restaurants', methods=['POST'])
def add_restaurant():
    data = request.json
    conn = get_db()
    conn.execute(
        'INSERT INTO restaurants (user_id, name, category, distance, budget, rating, created_at) VALUES (?,?,?,?,?,?,?)',
        (data['user_id'], data['name'], data.get('category', ''),
         data.get('distance', ''), data.get('budget', ''), data.get('rating', 3),
         datetime.now().isoformat())
    )
    conn.commit()
    rid = conn.execute('SELECT last_insert_rowid()').fetchone()[0]
    r = conn.execute('SELECT * FROM restaurants WHERE id=?', (rid,)).fetchone()
    conn.close()
    return jsonify(dict(r))


@app.route('/api/restaurants/<int:rid>', methods=['PUT'])
def update_restaurant(rid):
    data = request.json
    conn = get_db()
    conn.execute(
        'UPDATE restaurants SET name=?, category=?, distance=?, budget=?, rating=? WHERE id=?',
        (data['name'], data.get('category', ''), data.get('distance', ''),
         data.get('budget', ''), data.get('rating', 3), rid)
    )
    conn.commit()
    r = conn.execute('SELECT * FROM restaurants WHERE id=?', (rid,)).fetchone()
    conn.close()
    return jsonify(dict(r))


@app.route('/api/restaurants/<int:rid>', methods=['DELETE'])
def delete_restaurant(rid):
    conn = get_db()
    conn.execute('DELETE FROM restaurants WHERE id=?', (rid,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ── API: 历史记录 ──────────────────────────────────────────────────────
@app.route('/api/history/<user_id>', methods=['GET'])
def get_history(user_id):
    conn = get_db()
    rows = conn.execute(
        'SELECT * FROM history WHERE user_id=? ORDER BY chosen_at DESC LIMIT 100', (user_id,)
    ).fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/history', methods=['POST'])
def add_history():
    data = request.json
    conn = get_db()
    conn.execute(
        'INSERT INTO history (user_id, restaurant_id, restaurant_name, chosen_at) VALUES (?,?,?,?)',
        (data['user_id'], data.get('restaurant_id'), data['restaurant_name'],
         datetime.now().isoformat())
    )
    conn.commit()
    conn.close()
    return jsonify({'ok': True})


# ── API: 自定义类别（全局共享）────────────────────────────────────────
@app.route('/api/categories', methods=['GET'])
def get_categories():
    conn = get_db()
    rows = conn.execute('SELECT name FROM custom_categories ORDER BY id').fetchall()
    conn.close()
    return jsonify([dict(r) for r in rows])


@app.route('/api/categories', methods=['POST'])
def add_category():
    data = request.json
    name = (data.get('name') or '').strip()
    if not name:
        return jsonify({'error': 'name required'}), 400
    conn = get_db()
    conn.execute('INSERT OR IGNORE INTO custom_categories (name) VALUES (?)', (name,))
    conn.commit()
    conn.close()
    return jsonify({'ok': True, 'name': name})


# ── 前端入口 ───────────────────────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')


if __name__ == '__main__':
    app.run(debug=True, port=5050)
