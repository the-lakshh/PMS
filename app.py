from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from database import get_db, init_db
import os
import json
import io
import qrcode
from datetime import datetime, timedelta
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib import colors

app = Flask(__name__)
app.secret_key = 'pharmacy_secret_key'

# Initialize MongoDB
init_db()

@app.context_processor
def inject_today_date():
    return {'today_date': datetime.now().strftime('%Y-%m-%d')}

def generate_pdf_receipt(sale, items):
    buffer = io.BytesIO()
    p = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter

    # Header
    p.setFont("Helvetica-Bold", 24)
    p.drawCentredString(width/2, height - 50, "Pharmaxion Digital Receipt")
    
    p.setFont("Helvetica", 12)
    p.drawCentredString(width/2, height - 70, "Your Digital Pharmacy Partner")
    
    p.line(50, height - 85, width - 50, height - 85)

    # Bill Info
    p.setFont("Helvetica-Bold", 12)
    p.drawString(50, height - 110, f"Bill No: #{sale['id']}")
    # Split date and time if available
    sale_date_str = str(sale.get('sale_date', ''))
    if ' ' in sale_date_str:
        date_part, time_part = sale_date_str.split(' ', 1)
    else:
        date_part, time_part = sale_date_str, ''

    p.drawString(width - 150, height - 110, f"Date: {date_part}")
    if time_part:
        p.setFont("Helvetica", 10)
        p.drawString(width - 150, height - 125, f"Time: {time_part}")
    
    p.setFont("Helvetica", 11)
    p.drawString(50, height - 140, f"Customer: {sale.get('customer_name') or 'N/A'}")
    p.drawString(50, height - 155, f"Contact: {sale.get('customer_mobile') or 'N/A'}")
    p.drawString(width - 150, height - 140, f"Payment: {sale.get('payment_mode')}")
    p.drawString(width - 150, height - 155, f"Staff ID: #{sale.get('employee_id') or 'Admin'}")

    # Table Header
    y = height - 180
    p.setFont("Helvetica-Bold", 11)
    p.drawString(50, y, "Item Name")
    p.drawString(250, y, "Qty")
    p.drawString(320, y, "Price")
    p.drawString(420, y, "Discount")
    p.drawString(510, y, "Total")
    p.line(50, y - 5, width - 50, y - 5)

    # Table Body
    y -= 25
    p.setFont("Helvetica", 11)
    for item in items:
        p.drawString(50, y, item.get('name', ''))
        p.drawString(250, y, str(item.get('quantity', '')))
        price = item.get('price_at_sale', 0)
        p.drawString(320, y, f"INR {price:.2f}")
        # Try multiple keys for discount
        discount_pct = item.get('discount_percent', item.get('discount', 0))
        try:
            discount_str = f"{float(discount_pct):.0f}%"
        except Exception:
            discount_str = str(discount_pct)
        p.drawString(420, y, discount_str)
        p.drawString(510, y, f"INR {(item.get('quantity', 0) * price):.2f}")
        y -= 20
        if y < 150: # Leave space for QR
            p.showPage()
            y = height - 50

    p.line(50, y, width - 50, y)
    p.setFont("Helvetica-Bold", 14)
    p.drawString(400, y - 30, "Grand Total:")
    p.drawString(510, y - 30, f"INR {sale.get('total_amount', 0):.2f}")

    # Health Tip
    p.setFont("Helvetica-Oblique", 10)
    p.drawCentredString(width/2, 50, "Health Tip: Drink at least 8 glasses of water daily for better health!")
    p.drawCentredString(width/2, 35, "Thank you for choosing Pharmaxion!")

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer

@app.route('/download_bill/<int:id>')
def download_bill(id):
    db = get_db()
    sale = db.sales.find_one({'id': id})
    
    if not sale:
        return "Bill not found", 404
        
    pdf_buffer = generate_pdf_receipt(sale, sale['items'])
    return send_file(pdf_buffer, as_attachment=True, download_name=f"Pharmaxion_Bill_{id}.pdf", mimetype='application/pdf')

@app.route('/landing')
def landing():
    return render_template('landing.html')

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('landing'))
    return redirect(url_for('dashboard'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        db = get_db()
        user = db.users.find_one({'username': username, 'password': password})
        
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid username or password', 'danger')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    
    # Dashboard Stats
    total_medicines = db.medicines.count_documents({})
    low_stock = db.medicines.count_documents({"quantity": {"$lte": "$low_stock_threshold"}}) 
    # Actually, comparing two fields requires $expr or aggregation. Let's simplify or fix.
    low_stock = db.medicines.count_documents({"$expr": {"$lte": ["$quantity", "$low_stock_threshold"]}})
    
    today = datetime.now()
    today_str = today.strftime('%Y-%m-%d')
    next_month = (today + timedelta(days=30)).strftime('%Y-%m-%d')
    
    expiring_soon = db.medicines.count_documents({
        "expiry_date": {"$lte": next_month, "$gte": today_str}
    })
    
    # Today's Sales & Profit
    today_start = today.replace(hour=0, minute=0, second=0, microsecond=0)
    # SQLite stored dates as strings usually. MongoDB might store as strings or dates.
    # The migration script stored 'sale_date' from SQLite.
    # Let's assume they are strings for consistency with existing data if we didn't convert.
    # But for a fresh MongoDB system, ISO dates are better.
    
    pipeline = [
        {"$match": {"sale_date": {"$regex": f"^{today_str}"}}},
        {"$group": {
            "_id": None,
            "total_revenue": {"$sum": "$total_amount"},
            "total_profit": {"$sum": "$total_profit"}
        }}
    ]
    stats = list(db.sales.aggregate(pipeline))
    today_sales = stats[0]['total_revenue'] if stats else 0
    today_profit = stats[0]['total_profit'] if stats else 0
    
    return render_template('dashboard.html', 
                           total_medicines=total_medicines, 
                           low_stock=low_stock, 
                           expiring_soon=expiring_soon, 
                           today_sales=today_sales,
                           today_profit=today_profit)

@app.route('/employees', methods=['GET', 'POST'])
def employees():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        phone = request.form['phone']
        role = request.form['role']
        
        # In MongoDB, we'll auto-generate a numeric ID logic or use ObjectId
        # The user wanted 1001+. Let's get max ID or use a counter.
        last_emp = db.employees.find_one(sort=[("id", -1)])
        new_id = (last_emp['id'] + 1) if last_emp else 1001
        
        db.employees.insert_one({
            "id": new_id,
            "name": name,
            "email": email,
            "phone": phone,
            "role": role,
            "hire_date": datetime.now().strftime('%Y-%m-%d')
        })
        flash('Employee added successfully!', 'success')
        return redirect(url_for('employees'))
    
    # Get employees
    emp_list = list(db.employees.find())
    for emp in emp_list:
        emp['bill_count'] = db.sales.count_documents({"employee_id": emp['id']})
        # Sum total sales for this employee
        pipeline = [
            {"$match": {"employee_id": emp['id']}},
            {"$group": {"_id": None, "total": {"$sum": "$total_amount"}}}
        ]
        sales_total = list(db.sales.aggregate(pipeline))
        emp['total_sales'] = sales_total[0]['total'] if sales_total else 0
    return render_template('employees.html', employees=emp_list)

@app.route('/employees/delete/<int:id>', methods=['POST'])
def delete_employee(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    db = get_db()
    db.employees.delete_one({'id': id})
    flash('Employee removed.', 'warning')
    return redirect(url_for('employees'))

@app.route('/medicines')
def view_medicines():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    search_query = request.args.get('search', '')
    db = get_db()
    
    query = {}
    if search_query:
        query = {"$or": [
            {"name": {"$regex": search_query, "$options": "i"}},
            {"manufacturer": {"$regex": search_query, "$options": "i"}}
        ]}
        
    medicines = list(db.medicines.find(query))
    
    soon = datetime.now() + timedelta(days=30)
    soon_str = soon.strftime('%Y-%m-%d')
    
    return render_template('medicines.html', medicines=medicines, soon_str=soon_str, search_query=search_query)

@app.route('/medicines/add', methods=['GET', 'POST'])
def add_medicine():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        # Get max id
        db = get_db()
        last_med = db.medicines.find_one(sort=[("id", -1)])
        new_id = (last_med['id'] + 1) if last_med else 1
        
        db.medicines.insert_one({
            "id": new_id,
            "name": request.form['name'],
            "category": request.form['category'],
            "manufacturer": request.form['manufacturer'],
            "purchase_price": float(request.form['purchase_price']),
            "mrp": float(request.form['mrp']),
            "selling_price": float(request.form['selling_price']),
            "quantity": int(request.form['quantity']),
            "expiry_date": request.form['expiry_date'],
            "low_stock_threshold": int(request.form['low_stock_threshold'] or 10),
            "is_top_selling": 0
        })
        flash('Medicine added successfully!', 'success')
        return redirect(url_for('view_medicines'))
    
    return render_template('add_medicine.html')

@app.route('/medicines/edit/<int:id>', methods=['GET', 'POST'])
def edit_medicine(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    db = get_db()
    
    if request.method == 'POST':
        db.medicines.update_one({'id': id}, {"$set": {
            "name": request.form['name'],
            "category": request.form['category'],
            "manufacturer": request.form['manufacturer'],
            "purchase_price": float(request.form['purchase_price']),
            "mrp": float(request.form['mrp']),
            "selling_price": float(request.form['selling_price']),
            "quantity": int(request.form['quantity']),
            "expiry_date": request.form['expiry_date'],
            "low_stock_threshold": int(request.form['low_stock_threshold'] or 10)
        }})
        flash('Medicine updated successfully!', 'success')
        return redirect(url_for('view_medicines'))
        
    medicine = db.medicines.find_one({'id': id})
    return render_template('add_medicine.html', medicine=medicine)

@app.route('/medicines/delete/<int:id>', methods=['POST'])
def delete_medicine(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
        
    db = get_db()
    db.execute('DELETE FROM Medicines WHERE id = ?', (id,))
    db.commit()
    db.close()
    flash('Medicine deleted successfully!', 'warning')
    return redirect(url_for('view_medicines'))

@app.route('/api/search_medicines')
def api_search_medicines():
    q = request.args.get('q', '')
    if len(q) < 2:
        return jsonify([])
    
    db = get_db()
    medicines = list(db.medicines.find({"name": {"$regex": q, "$options": "i"}}, {"_id": 0, "id": 1, "name": 1, "selling_price": 1, "mrp": 1, "purchase_price": 1, "quantity": 1}))
    return jsonify(medicines)

@app.route('/billing')
def billing():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    db = get_db()
    employees = list(db.employees.find({}, {"id": 1, "name": 1}))
    return render_template('billing.html', employees=employees)

@app.route('/generate_bill', methods=['POST'])
def generate_bill():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    import json, re
    cart_data = json.loads(request.form.get('cart_data', '[]'))
    customer_name = request.form.get('customer_name')
    customer_mobile = request.form.get('customer_mobile')
    employee_id = request.form.get('employee_id')
    payment_mode = request.form.get('payment_mode')
    
    # Validation
    if not customer_mobile or not re.match(r'^[0-9]{10}$', customer_mobile):
        flash('Invalid Customer Mobile! Exactly 10 digits required.', 'danger')
        return redirect(url_for('billing'))
    
    if not employee_id:
        flash('Employee ID is required!', 'danger')
        return redirect(url_for('billing'))
        
    if not cart_data:
        flash('Cart is empty!', 'danger')
        return redirect(url_for('billing'))
    
    db = get_db()
    try:
        total_amount = sum(item['sale_price'] * item['qty'] for item in cart_data)
        total_profit = sum(item['profit'] for item in cart_data)
        
        # Get new Sale ID
        last_sale = db.sales.find_one(sort=[("id", -1)])
        sale_id = (last_sale['id'] + 1) if last_sale else 1
        
        sale_doc = {
            "id": sale_id,
            "sale_date": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "total_amount": total_amount,
            "total_profit": total_profit,
            "customer_name": customer_name,
            "customer_mobile": customer_mobile,
            "employee_id": int(employee_id),
            "payment_mode": payment_mode,
            "payment_status": "Paid",
            "items": []
        }
        
        for item in cart_data:
            item_doc = {
                "medicine_id": item['id'],
                "name": item['name'],
                "quantity": item['qty'],
                "price_at_sale": item['sale_price'],
                "discount_percent": item['discount'],
                "profit_item": item['profit'] / item['qty']
            }
            sale_doc['items'].append(item_doc)
            
            # Update Stock
            db.medicines.update_one({'id': item['id']}, {"$inc": {"quantity": -item['qty']}})
        
        db.sales.insert_one(sale_doc)
        
        # Simulated SMS
        if customer_mobile:
            print(f"SIMULATED SMS to {customer_mobile}: Thank you for your purchase at Pharmaxion! Bill #{sale_id} generated. INR {total_amount:.2f}")

        flash('Bill generated successfully!', 'success')
        return redirect(url_for('view_bill', id=sale_id))
    except Exception as e:
        flash(f'Error generating bill: {str(e)}', 'danger')
        return redirect(url_for('billing'))

@app.route('/bill/<int:id>')
def view_bill(id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    db = get_db()
    sale = db.sales.find_one({'id': id})
    
    if not sale:
        flash('Bill not found!', 'danger')
        return redirect(url_for('dashboard'))
        
    # Get employee name
    emp = db.employees.find_one({'id': sale['employee_id']})
    sale['employee_name'] = emp['name'] if emp else 'Admin'
    
    return render_template('bill_detail.html', sale=sale, items=sale['items'])

@app.route('/sales')
def sales_report():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    selected_date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    db = get_db()
    
    # regex for date match
    date_regex = f"^{selected_date}"
    
    sales = list(db.sales.find({"sale_date": {"$regex": date_regex}}).sort("sale_date", -1))
    
    pipeline_totals = [
        {"$match": {"sale_date": {"$regex": date_regex}}},
        {"$group": {
            "_id": None,
            "revenue": {"$sum": "$total_amount"},
            "profit": {"$sum": "$total_profit"}
        }}
    ]
    totals = list(db.sales.aggregate(pipeline_totals))
    total_revenue = totals[0]['revenue'] if totals else 0
    total_profit = totals[0]['profit'] if totals else 0
    
    # Employee-wise performance
    pipeline_emp = [
        {"$match": {"sale_date": {"$regex": date_regex}}},
        {"$group": {
            "_id": "$employee_id",
            "bill_count": {"$sum": 1},
            "revenue": {"$sum": "$total_amount"},
            "profit": {"$sum": "$total_profit"}
        }}
    ]
    emp_perf_data = list(db.sales.aggregate(pipeline_emp))
    
    # Map employee names
    emp_perf = []
    for ep in emp_perf_data:
        emp = db.employees.find_one({"id": ep['_id']})
        emp_perf.append({
            "employee_id": ep['_id'],
            "name": emp['name'] if emp else 'Unknown',
            "bill_count": ep['bill_count'],
            "revenue": ep['revenue'],
            "profit": ep['profit']
        })
    
    return render_template('sales.html', sales=sales, total_revenue=total_revenue, total_profit=total_profit, emp_perf=emp_perf, selected_date=selected_date)

if __name__ == '__main__':
    app.run(debug=True)
