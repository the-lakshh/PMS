import sqlite3

def migrate_employee_ids():
    conn = sqlite3.connect('pharmacy.db')
    cursor = conn.cursor()
    
    print("Starting Employee ID migration...")
    
    # 1. Get existing employees
    cursor.execute("SELECT id FROM Employees")
    employees = cursor.fetchall()
    
    # We update ids by adding 1000 to them if they are small
    # To avoid primary key conflicts, we do this in a temporary way or in descending order if IDs are sequential
    
    # Sort IDs descending to avoid overlapping during update if we update in place
    sorted_ids = sorted([e[0] for e in employees], reverse=True)
    
    # Disable foreign keys temporarily if needed, but SQLite might just allow updates if we are careful
    cursor.execute("PRAGMA foreign_keys = OFF;")
    
    for old_id in sorted_ids:
        new_id = old_id + 1000
        print(f"Migrating ID {old_id} -> {new_id}")
        
        # Update Sales table first (Foreign Key)
        cursor.execute("UPDATE Sales SET employee_id = ? WHERE employee_id = ?", (new_id, old_id))
        
        # Update Employees table
        cursor.execute("UPDATE Employees SET id = ? WHERE id = ?", (new_id, old_id))
        
    # 2. Update the autoincrement counter for Employees table
    # We find the max ID and set the sequence
    cursor.execute("SELECT MAX(id) FROM Employees")
    max_id = cursor.fetchone()[0] or 1000
    
    cursor.execute("DELETE FROM sqlite_sequence WHERE name='Employees'")
    cursor.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('Employees', ?)", (max_id,))
    
    cursor.execute("PRAGMA foreign_keys = ON;")
    
    conn.commit()
    conn.close()
    print(f"Migration complete. Next employee ID will start from {max_id + 1}.")

if __name__ == "__main__":
    migrate_employee_ids()
