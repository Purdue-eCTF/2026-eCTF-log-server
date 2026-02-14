import psycopg2

try:
    conn = psycopg2.connect(
        dbname="eCTF_2026_logserver",
        user="ryanchan",
        password="b01lers",
        host="localhost",
        port=5432,
    )
    print("Connection Success!")
    conn.close()
except Exception as e:
    print(f"Connection Failed: {e}")
