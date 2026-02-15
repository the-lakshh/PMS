import sqlite3
from pymongo import MongoClient
from datetime import datetime
import json

def migrate():
    # Connect to SQLite
    sqlite_conn = sqlite3.connect('pharmacy.db')
    sqlite_conn.row_factory = sqlite3.Row
    sqlite_cursor = sqlite_conn.cursor()

    # Connect to MongoDB
    mongo_client = MongoClient('mongodb://localhost:27017/')
    db = mongo_client['pharmaxion']

    print("Dropping existing collections for a clean migration...")
    db.users.drop()
    db.employees.drop()
    db.medicines.drop()
    db.sales.drop()

    # 1. Migrate Users
    print("Migrating Users...")
    users = sqlite_cursor.execute('SELECT * FROM Users').fetchall()
    if users:
        db.users.insert_many([dict(u) for u in users])

    # 2. Migrate Employees
    print("Migrating Employees...")
    employees = sqlite_cursor.execute('SELECT * FROM Employees').fetchall()
    if employees:
        db.employees.insert_many([dict(e) for e in employees])

    # 3. Migrate Medicines
    print("Migrating Medicines...")
    medicines = sqlite_cursor.execute('SELECT * FROM Medicines').fetchall()
    if medicines:
        db.medicines.insert_many([dict(m) for m in medicines])

    # 4. Migrate Sales with Nested Sale_Items
    print("Migrating Sales and Items...")
    sales = sqlite_cursor.execute('SELECT * FROM Sales').fetchall()
    for sale in sales:
        sale_data = dict(sale)
        sale_id = sale_data['id']
        
        # Fetch items for this sale
        items = sqlite_cursor.execute('''
            SELECT si.*, m.name 
            FROM Sale_Items si 
            JOIN Medicines m ON si.medicine_id = m.id 
            WHERE si.sale_id = ?
        ''', (sale_id,)).fetchall()
        
        sale_data['items'] = [dict(i) for i in items]
        
        # In MongoDB, we'll store 'id' as 'id' and let MongoDB generate '_id' 
        # or we can use SQLite id as '_id'. To keep it simple for now, we'll keep 'id'.
        db.sales.insert_one(sale_data)

    print("Data migration complete!")
    sqlite_conn.close()
    mongo_client.close()

if __name__ == "__main__":
    migrate()
