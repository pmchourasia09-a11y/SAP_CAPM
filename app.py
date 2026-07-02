import sqlite3
from flask import Flask, render_template, request, redirect, jsonify
import datetime
import requests

app = Flask(__name__)
DB_FILE = "database.db"

def get_db_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS habit_tracker (
            date TEXT PRIMARY KEY,
            diet INTEGER DEFAULT 0,
            protein INTEGER DEFAULT 0,
            workout INTEGER DEFAULT 0,
            water INTEGER DEFAULT 0,
            traya INTEGER DEFAULT 0,
            weight REAL,
            notes TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date TEXT,
            description TEXT,
            category TEXT,
            cost REAL,
            payment_mode TEXT
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ai_reports (
            week_ending TEXT PRIMARY KEY,
            report_text TEXT
        )
    ''')
    conn.commit()
    conn.close()

@app.route('/')
def index():
    conn = get_db_connection()
    tracker_data = conn.execute('SELECT * FROM habit_tracker ORDER BY date DESC LIMIT 7').fetchall()
    tracker_data = list(reversed(tracker_data))
    expenses_data = conn.execute('SELECT * FROM expenses ORDER BY date DESC').fetchall()
    latest_report = conn.execute('SELECT * FROM ai_reports ORDER BY week_ending DESC LIMIT 1').fetchone()
    conn.close()
    return render_template('index.html', tracker=tracker_data, expenses=expenses_data, report=latest_report)

@app.route('/update_tracker', methods=['POST'])
def update_tracker():
    conn = get_db_connection()
    dates = request.form.getlist('date[]')
    
    for i, date_str in enumerate(dates):
        diet = 1 if request.form.get(f'diet_{date_str}') else 0
        protein = 1 if request.form.get(f'protein_{date_str}') else 0
        workout = 1 if request.form.get(f'workout_{date_str}') else 0
        water = 1 if request.form.get(f'water_{date_str}') else 0
        traya = 1 if request.form.get(f'traya_{date_str}') else 0
        weight = request.form.getlist('weight[]')[i]
        notes = request.form.getlist('notes[]')[i]
        
        weight = float(weight) if weight else None
        
        conn.execute('''
            INSERT INTO habit_tracker (date, diet, protein, workout, water, traya, weight, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(date) DO UPDATE SET
                diet=excluded.diet, protein=excluded.protein, workout=excluded.workout,
                water=excluded.water, traya=excluded.traya, weight=excluded.weight, notes=excluded.notes
        ''', (date_str, diet, protein, workout, water, traya, weight, notes))
        
    conn.commit()
    conn.close()
    return redirect('/')

@app.route('/add_expense', methods=['POST'])
def add_expense():
    date = request.form.get('exp_date')
    desc = request.form.get('exp_desc')
    cat = request.form.get('exp_cat')
    cost = request.form.get('exp_cost')
    mode = request.form.get('exp_mode')
    
    if desc and cost:
        conn = get_db_connection()
        conn.execute('INSERT INTO expenses (date, description, category, cost, payment_mode) VALUES (?, ?, ?, ?, ?)',
                     (date, desc, cat, float(cost), mode))
        conn.commit()
        conn.close()
    return redirect('/')

@app.route('/generate_ai_report', methods=['POST'])
def generate_ai_report():
    conn = get_db_connection()
    rows = conn.execute('SELECT * FROM habit_tracker ORDER BY date DESC LIMIT 7').fetchall()
    expenses = conn.execute('SELECT SUM(cost) as total FROM expenses').fetchone()
    conn.close()
    
    history_summary = ""
    for r in rows:
        history_summary += f"Date: {r['date']}, Weight: {r['weight']}kg, Diet Check: {r['diet']}, Protein Metric: {r['protein']}, Workout Done: {r['workout']}, Water Target: {r['water']}, Traya Serum Applied: {r['traya']}. Notes: {r['notes']}\n"
    
    total_spend = expenses['total'] if expenses['total'] else 0

    ai_prompt = f"""
    You are an Elite AI Athletic Performance & Trichology Expert Coach. 
    Review this athlete's metrics over the last 7 days and formulate a crisp execution analysis.
    Current Baseline Profile: Start weight 96kg, daily budget target 1,800 kcal, target protein 145g, water goal 4L, running active Traya hair regimen.
    
    Logged Activity Data:
    {history_summary}
    
    Cumulative Financial Investment Tracked: ₹{total_spend}
    
    Output structured markdown response containing:
    1. Performance Grade (A/B/C) based strictly on compliance metrics.
    2. Weight Trend Analysis & Metabolic Assessment.
    3. Hair Follicle Protection Audit (Critique on consistency of Traya + Water intake + Sweat management).
    4. Actionable Course Corrections for the upcoming week.
    Keep sentences short, explicit, and direct.
    """
    
    try:
        ollama_url = "http://localhost:11434/api/generate"
        payload = {
            "model": "llama3",
            "prompt": ai_prompt,
            "stream": False
        }
        response = requests.post(ollama_url, json=payload, timeout=30)
        ai_analysis_text = response.json().get('response', 'AI processing error.')
    except Exception as e:
        ai_analysis_text = f"Local Agent Offline. (Error connecting to Ollama: {str(e)}). Please verify Ollama application is actively running on port 11434."

    today_str = datetime.date.today().strftime("%Y-%m-%d")
    conn = get_db_connection()
    conn.execute('INSERT INTO ai_reports (week_ending, report_text) VALUES (?, ?) ON CONFLICT(week_ending) DO UPDATE SET report_text=excluded.report_text', 
                 (today_str, ai_analysis_text))
    conn.commit()
    conn.close()
    
    return redirect('/')

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
