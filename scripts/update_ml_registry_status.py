import psycopg2

conn = psycopg2.connect('postgresql://postgres:postgres@localhost:5432/athlete_mgmt')
cur = conn.cursor()
cur.execute("""
    UPDATE ml_models 
    SET description = 'Experimental benchmark prototype trained on synthetic athletic combine data. Not validated for clinical or contract-binding scouting decisions.'
    WHERE name = 'SprintTrajectoryForecaster';
""")
conn.commit()
conn.close()
print("Updated ml_models description successfully.")
