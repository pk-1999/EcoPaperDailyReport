import argparse
import sqlite3
import sys
import os

# Ensure the current directory is in the python path so we can import modules
sys.path.append(os.getcwd())

from modules.database import Database
from config.settings import Config
from utils.logger import logger

def delete_records(date_str):
    print(f"Initializing database connection...")
    try:
        db = Database()
    except Exception as e:
        print(f"Failed to initialize Database class: {e}")
        return

    # 1. Find URLs to delete from SQLite
    print(f"Searching for records with report_date = {date_str} in SQLite...")
    conn = sqlite3.connect(db.db_path)
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT url, title FROM papers WHERE report_date = ?", (date_str,))
        rows = cursor.fetchall()
    except Exception as e:
        print(f"Error querying SQLite: {e}")
        conn.close()
        return
    
    if not rows:
        print(f"No records found for date: {date_str}")
        conn.close()
        return

    urls_to_delete = [row[0] for row in rows]
    
    print(f"Found {len(urls_to_delete)} records to delete.")
    # for i, (url, title) in enumerate(rows):
    #     print(f" - {i+1}. {title} ({url})")

    # 2. Delete from ChromaDB
    if urls_to_delete:
        print("Deleting from Vector DB (ChromaDB)...")
        try:
            # ChromaDB delete expects ids
            # Note: In store_embeddings, ids are set to str(p.get('url', ''))
            db.collection.delete(ids=urls_to_delete)
            print(f"Successfully requested deletion from Vector DB.")
        except Exception as e:
            print(f"Error deleting from Vector DB: {e}")

    # 3. Delete from SQLite
    print("Deleting from SQLite DB...")
    try:
        cursor.execute("DELETE FROM papers WHERE report_date = ?", (date_str,))
        deleted_count = cursor.rowcount
        conn.commit()
        print(f"Deleted {deleted_count} records from SQLite DB.")
    except Exception as e:
        print(f"Error deleting from SQLite DB: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Delete paper records by report date.")
    parser.add_argument("date", help="Date in YYYY-MM-DD format (e.g., 2025-12-17)")
    args = parser.parse_args()
    
    delete_records(args.date)
