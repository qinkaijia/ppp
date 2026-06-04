from flask import Flask, request, jsonify, render_template
from flask_socketio import SocketIO
from flask_cors import CORS
import database as db
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = 'secret!'
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')
CORS(app)

# 初始化数据库
db.init_db()

# 阈值缓存（与 STM32 默认值保持一致）
thresholds = {'t': 35.0, 'h': 80.0, 'd': 10, 'tt': 35, 'ht': 80, 'dt': 10, 'fm': 0, 'fs': 0}

# 待同步阈值保护窗口（网页修改后，STM32 确认前的保护期）
PENDING_TIMEOUT = 3
pending_thresholds = {}  # 格式: {key: {'value': value, 'ts': timestamp}}


def is_pending_active(key):
    if key not in pending_thresholds:
        return False
    if time.time() - pending_thresholds[key]['ts'] > PENDING_TIMEOUT:
        del pending_thresholds[key]
        return False
    return True


# 数据库记录控制
last_db_save_time = 0
DB_SAVE_INTERVAL = 120  # 每 2 分钟记录一次
DB_MAX_RECORDS = 200


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/data', methods=['POST'])
def receive_data():
    global last_db_save_time
    data = request.get_json()
    if not data:
        return jsonify({"status": "error", "msg": "no data"}), 400

    # 处理阈值同步（带 pending 保护，防止网页修改后被 STM32 旧值覆盖）
    up_down_map = {'tt': 't', 'ht': 'h', 'dt': 'd'}
    for up_key, down_key in up_down_map.items():
        if up_key in data:
            if is_pending_active(up_key):
                if data[up_key] == pending_thresholds[up_key]['value']:
                    del pending_thresholds[up_key]  # STM32 已确认新值
                else:
                    data[up_key] = pending_thresholds[up_key]['value']  # 用待同步值覆盖旧值
            if not is_pending_active(up_key):
                thresholds[up_key] = data[up_key]
                thresholds[down_key] = data[up_key]

    for key in ['fm', 'fs']:
        if key in data:
            if is_pending_active(key):
                if data[key] == pending_thresholds[key]['value']:
                    del pending_thresholds[key]
                else:
                    data[key] = pending_thresholds[key]['value']
            if not is_pending_active(key):
                thresholds[key] = data[key]

    # 实时推送（data 中的阈值字段可能已被 pending 值覆盖）
    socketio.emit('sensor_update', data)

    # 每 2 分钟存一次数据库
    now = time.time()
    if now - last_db_save_time >= DB_SAVE_INTERVAL:
        db.save_data(data)
        db.trim_history(DB_MAX_RECORDS)
        last_db_save_time = now

    return jsonify({"status": "ok"})


@app.route('/api/latest')
def latest():
    return jsonify(db.get_latest())


@app.route('/api/history')
def history():
    limit = request.args.get('limit', 100, type=int)
    return jsonify(db.get_history(limit))


@app.route('/api/threshold', methods=['GET', 'POST'])
def threshold():
    global thresholds
    if request.method == 'POST':
        data = request.get_json()
        if data:
            # 网页修改的阈值，设置 pending 保护窗口
            up_map = {'t': 'tt', 'h': 'ht', 'd': 'dt'}
            for k in ['t', 'h', 'd']:
                if k in data:
                    thresholds[k] = data[k]
                    thresholds[up_map[k]] = data[k]
                    pending_thresholds[up_map[k]] = {'value': data[k], 'ts': time.time()}
            for k in ['fm', 'fs']:
                if k in data:
                    thresholds[k] = data[k]
                    pending_thresholds[k] = {'value': data[k], 'ts': time.time()}
            # 兼容：如果直接收到上行键（tt/ht/dt），也更新缓存
            down_map = {'tt': 't', 'ht': 'h', 'dt': 'd'}
            for k in ['tt', 'ht', 'dt']:
                if k in data:
                    thresholds[k] = data[k]
                    thresholds[down_map[k]] = data[k]
        return jsonify({"status": "ok", "thresholds": thresholds})
    return jsonify(thresholds)


if __name__ == '__main__':
    socketio.run(app, host='0.0.0.0', port=5000, debug=True)
