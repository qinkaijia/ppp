import sqlite3
from datetime import datetime

DB_PATH = 'sensor.db'


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # 创建表（新结构包含阈值字段）
    c.execute('''
        CREATE TABLE IF NOT EXISTS sensors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            temp REAL,
            hum REAL,
            dist INTEGER,
            motion INTEGER,
            fan INTEGER,
            alarm INTEGER,
            tt INTEGER DEFAULT 35,
            ht INTEGER DEFAULT 80,
            dt INTEGER DEFAULT 10,
            fm INTEGER DEFAULT 0,
            fs INTEGER DEFAULT 0,
            timestamp TEXT
        )
    ''')
    # 兼容旧表：检查并添加新列
    c.execute("PRAGMA table_info(sensors)")
    columns = [col[1] for col in c.fetchall()]
    for col in ['tt', 'ht', 'dt', 'fm', 'fs']:
        if col not in columns:
            c.execute(f"ALTER TABLE sensors ADD COLUMN {col} INTEGER DEFAULT 0")
    conn.commit()
    conn.close()


def save_data(data):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        INSERT INTO sensors (temp, hum, dist, motion, fan, alarm, tt, ht, dt, fm, fs, timestamp)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        data.get('t', 0),
        data.get('h', 0),
        data.get('d', -1),
        data.get('m', 0),
        data.get('f', 0),
        data.get('a', 0),
        data.get('tt', 35),
        data.get('ht', 80),
        data.get('dt', 10),
        data.get('fm', 0),
        data.get('fs', 0),
        datetime.now().isoformat()
    ))
    conn.commit()
    conn.close()


def get_latest():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM sensors ORDER BY id DESC LIMIT 1')
    row = c.fetchone()
    conn.close()
    if row:
        return {
            'id': row[0],
            't': row[1], 'h': row[2], 'd': row[3],
            'm': row[4], 'f': row[5], 'a': row[6],
            'tt': row[7], 'ht': row[8], 'dt': row[9],
            'fm': row[10], 'fs': row[11],
            'timestamp': row[12]
        }
    return {}


def get_history(limit=100):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT * FROM sensors ORDER BY id DESC LIMIT ?', (limit,))
    rows = c.fetchall()
    conn.close()
    result = []
    for r in reversed(rows):
        result.append({
            'id': r[0],
            't': r[1], 'h': r[2], 'd': r[3],
            'm': r[4], 'f': r[5], 'a': r[6],
            'tt': r[7], 'ht': r[8], 'dt': r[9],
            'fm': r[10], 'fs': r[11],
            'timestamp': r[12]
        })
    return result


def trim_history(max_count=200):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('SELECT COUNT(*) FROM sensors')
    count = c.fetchone()[0]
    if count > max_count:
        c.execute('DELETE FROM sensors WHERE id <= (SELECT id FROM sensors ORDER BY id DESC LIMIT 1 OFFSET ?)', (max_count,))
        conn.commit()
    conn.close()
