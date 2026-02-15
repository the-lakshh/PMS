from pymongo import MongoClient
import os

MONGO_URI = os.getenv('MONGO_URI', 'mongodb://localhost:27017/')
DB_NAME = 'pharmaxion'

def get_db():
    client = MongoClient(MONGO_URI)
    return client[DB_NAME]

def init_db():
    db = get_db()
    
    # MongoDB creates collections on first insertion, 
    # but we can create indexes here for performance and uniqueness.
    
    # Users (Admin)
    db.users.create_index("username", unique=True)
    
    # Employees
    db.employees.create_index("email", unique=True)
    
    # Medicines
    db.medicines.create_index("name")
    
    # Sales
    db.sales.create_index("sale_date")
    
    # Add default admin if not exists
    if db.users.count_documents({"username": "admin"}) == 0:
        db.users.insert_one({
            "username": "admin",
            "password": "admin123"
        })
    
    print("MongoDB initialization/index check complete.")

if __name__ == "__main__":
    init_db()
