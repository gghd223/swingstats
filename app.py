from flask import Flask, render_template, request, redirect, url_for, session, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
import os, json

app = Flask(__name__)
app.secret_key = os.environ.get('SWING_SECRET', 'devsecret')

DATA_DIR = os.path.join(app.root_path, 'data')
USERS_FILE = os.path.join(DATA_DIR, 'users.json')
GAMES_FILE = os.path.join(DATA_DIR, 'games.json')

os.makedirs(DATA_DIR, exist_ok=True)

# ---------------------- Utility Functions ----------------------
def load_json(path, default):
    if not os.path.exists(path):
        return default
    with open(path, 'r') as f:
        return json.load(f)

def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(data, f, indent=2)

def load_users():
    return load_json(USERS_FILE, {"users": []})

def save_users(data):
    save_json(USERS_FILE, data)

def load_games():
    return load_json(GAMES_FILE, {"games": []})

def save_games(data):
    save_json(GAMES_FILE, data)

def calc_avg_handicap(games):
    if not games:
        return None
    vals = [g.get('handicap') for g in games if isinstance(g.get('handicap'), (int, float))]
    if not vals:
        return None
    return round(sum(vals) / len(vals), 1)

# ---------------------- Authentication ----------------------
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        if not username or not password:
            return render_template('register.html', error='Please fill in all fields.')
        users_data = load_users()
        if any(u['username'].lower() == username.lower() for u in users_data['users']):
            return render_template('register.html', error='Username already exists.')
        users_data['users'].append({
            "username": username,
            "password": generate_password_hash(password)
        })
        save_users(users_data)
        session['user'] = username
        return redirect(url_for('swingstats'))
    return render_template('register.html')

@app.route('/', methods=['GET', 'POST'])
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        users_data = load_users()
        user = next((u for u in users_data['users'] if u['username'].lower() == username.lower()), None)
        if not user or not check_password_hash(user['password'], password):
            return render_template('login.html', error='Invalid username or password.')
        session['user'] = username
        return redirect(url_for('swingstats'))
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('login'))

# ---------------------- Main Pages ----------------------
@app.route('/swingstats')
def swingstats():
    if 'user' not in session:
        return redirect(url_for('login'))
    data = load_games()
    avg = calc_avg_handicap(data.get('games', []))
    last = data.get('games', [])[-1] if data.get('games') else None
    return render_template('swingstats.html', user=session['user'], avg=avg, games=data.get('games', []), last=last)

@app.route('/clubs')
def clubs():
    if 'user' not in session:
        return redirect(url_for('login'))
    return render_template('clubs.html', user=session['user'])

# ---------------------- API ----------------------
@app.route('/api/games', methods=['GET', 'POST'])
def api_games():
    if 'user' not in session:
        return jsonify({"error": "Not logged in"}), 403
    if request.method == 'GET':
        return jsonify(load_games())
    payload = request.json
    data = load_games()
    if payload.get('action') == 'add':
        game = payload.get('game', {})
        try:
            par_total = sum(int(h.get('par', 0)) for h in game.get('holes', []))
            score_total = sum(int(h.get('score', 0)) for h in game.get('holes', []))
            game['par_total'] = par_total
            game['score_total'] = score_total
            game['handicap'] = round((score_total - par_total) / (len(game.get('holes', [])) / 18 if len(game.get('holes', [])) else 1), 1)
        except Exception:
            game['handicap'] = None
        data.setdefault('games', []).append(game)
        save_games(data)
        return jsonify({"status": "ok", "game": game})
    elif payload.get('action') == 'update':
        idx = int(payload.get('index', -1))
        if 0 <= idx < len(data.get('games', [])):
            data['games'][idx] = payload.get('game', data['games'][idx])
            save_games(data)
            return jsonify({"status": "ok", "game": data['games'][idx]})
        return jsonify({"status": "error", "msg": "bad index"}), 400
    return jsonify({"status": "error", "msg": "unknown action"}), 400

if __name__ == '__main__':
    app.run(debug=True)
