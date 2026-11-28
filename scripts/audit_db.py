import psycopg2
import json

conn = psycopg2.connect('postgresql://postgres:postgres@localhost:5432/athlete_mgmt')
cur = conn.cursor()

tables = [
    'users', 'athlete_profiles', 'athlete_measurements', 'athlete_goals', 'athlete_sport_profiles',
    'performance_tests', 'performance_records', 'performance_benchmarks', 'training_plans',
    'training_sessions', 'training_exercises', 'nutrition_meals', 'nutrition_goals',
    'hydration_logs', 'health_metric_types', 'health_metric_records', 'recovery_records',
    'wearable_devices', 'wearable_connections', 'injury_records', 'ml_models',
    'ml_model_versions', 'ml_predictions', 'ml_recommendations'
]

cur.execute("""
SELECT table_name 
FROM information_schema.tables 
WHERE table_schema = 'public' 
ORDER BY table_name;
""")
existing_tables = [r[0] for r in cur.fetchall()]
print(f"Total tables in DB: {len(existing_tables)}")

# Check users to see if they are development fixtures
cur.execute("SELECT COUNT(*) FROM users;")
total_users = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM users WHERE email LIKE '%@example.com' OR email LIKE '%fixture%' OR email LIKE '%test%';")
fixture_users = cur.fetchone()[0]
print(f"Total users: {total_users}, Fixture/Example users: {fixture_users}")

results = {}
for t in tables:
    if t not in existing_tables:
        results[t] = {'exists': False}
        continue
    
    cur.execute(f'SELECT COUNT(*) FROM "{t}";')
    cnt = cur.fetchone()[0]
    
    cur.execute(f"""
        SELECT column_name, data_type 
        FROM information_schema.columns 
        WHERE table_schema = 'public' AND table_name = '{t}';
    """)
    cols = cur.fetchall()
    col_names = [c[0] for c in cols]
    
    athlete_col = None
    for c in ['athlete_id', 'user_id', 'athlete_profile_id', 'id']:
        if c in col_names and (c != 'id' or t in ['users', 'athlete_profiles']):
            athlete_col = c
            break
            
    date_col = None
    for c in ['tested_at', 'recorded_at', 'session_date', 'date', 'logged_at', 'start_time', 'created_at']:
        if c in col_names:
            date_col = c
            break

    n_athletes = None
    min_date, max_date = None, None
    dist = {}
    if athlete_col and cnt > 0:
        cur.execute(f'SELECT COUNT(DISTINCT "{athlete_col}") FROM "{t}";')
        n_athletes = cur.fetchone()[0]
        cur.execute(f"""
            SELECT MIN(cnt), MAX(cnt), ROUND(AVG(cnt), 2), PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY cnt)
            FROM (SELECT "{athlete_col}", COUNT(*) as cnt FROM "{t}" GROUP BY "{athlete_col}") s;
        """)
        row = cur.fetchone()
        dist = {'min': row[0], 'max': row[1], 'avg': float(row[2]) if row[2] else 0, 'median': float(row[3]) if row[3] else 0}

    if date_col and cnt > 0:
        cur.execute(f'SELECT MIN("{date_col}"), MAX("{date_col}") FROM "{t}";')
        drow = cur.fetchone()
        min_date, max_date = str(drow[0]), str(drow[1])

    nulls = {}
    if cnt > 0:
        for c in col_names:
            cur.execute(f'SELECT COUNT(*) FROM "{t}" WHERE "{c}" IS NULL;')
            nc = cur.fetchone()[0]
            nulls[c] = round(nc / cnt * 100, 2)

    results[t] = {
        'exists': True,
        'row_count': cnt,
        'athlete_col': athlete_col,
        'distinct_athletes': n_athletes,
        'dist': dist,
        'date_col': date_col,
        'min_date': min_date,
        'max_date': max_date,
        'col_count': len(col_names),
        'null_percentages': nulls
    }

with open('audit_results.json', 'w') as f:
    json.dump(results, f, indent=2)

print("Audit written to audit_results.json successfully.")
conn.close()
