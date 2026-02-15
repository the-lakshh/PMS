import sqlite3

def migrate():
    conn = sqlite3.connect('pharmacy.db')
    cursor = conn.cursor()
    
    # 1. Update Medicines table
    try:
        cursor.execute('ALTER TABLE Medicines ADD COLUMN purchase_price REAL')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Medicines ADD COLUMN mrp REAL')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Medicines ADD COLUMN is_top_selling INTEGER DEFAULT 0')
    except sqlite3.OperationalError: pass

    # 2. Update Sales table
    try:
        cursor.execute('ALTER TABLE Sales ADD COLUMN total_profit REAL DEFAULT 0')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Sales ADD COLUMN customer_name TEXT')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Sales ADD COLUMN customer_mobile TEXT')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Sales ADD COLUMN employee_id INTEGER')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Sales ADD COLUMN payment_mode TEXT')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Sales ADD COLUMN payment_status TEXT DEFAULT "Paid"')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Sales ADD COLUMN bill_token TEXT')
    except sqlite3.OperationalError: pass

    # 3. Update Sale_Items table
    try:
        cursor.execute('ALTER TABLE Sale_Items ADD COLUMN discount_percent REAL DEFAULT 0')
    except sqlite3.OperationalError: pass
    
    try:
        cursor.execute('ALTER TABLE Sale_Items ADD COLUMN profit_item REAL DEFAULT 0')
    except sqlite3.OperationalError: pass

    # 4. Update Users table
    try:
        cursor.execute('ALTER TABLE Users ADD COLUMN google_id TEXT')
    except sqlite3.OperationalError: pass

    conn.commit()
    conn.close()
    print("Migration completed.")

if __name__ == "__main__":
    migrate()
