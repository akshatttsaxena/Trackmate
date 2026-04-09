# app.py - Main Streamlit Application
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
import sqlite3
import os
import json
import calendar
from PIL import Image
import hashlib

# Set page configuration
st.set_page_config(
    page_title="Student Manager",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Initialize database connection
def init_db():
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    # Create tables if they don't exist
    c.execute('''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        income REAL DEFAULT 0.0
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        marks REAL NOT NULL,
        max_marks REAL DEFAULT 100.0,
        priority TEXT DEFAULT 'Moderate Priority',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS expenses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        category TEXT NOT NULL,
        amount REAL NOT NULL,
        description TEXT,
        date TEXT NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    
    c.execute('''
    CREATE TABLE IF NOT EXISTS timetables (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        day TEXT NOT NULL,
        schedule TEXT NOT NULL,
        generated_on TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    ''')
    
    conn.commit()
    conn.close()

# Hash password function
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# User authentication functions
def register_user(username, email, password, income=0.0):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    try:
        password_hash = hash_password(password)
        c.execute("INSERT INTO users (username, email, password_hash, income) VALUES (?, ?, ?, ?)",
                 (username, email, password_hash, income))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def login_user(username, password):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    password_hash = hash_password(password)
    c.execute("SELECT id, username FROM users WHERE username = ? AND password_hash = ?", 
             (username, password_hash))
    user = c.fetchone()
    conn.close()
    
    return user

def get_user_info(user_id):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    c.execute("SELECT id, username, email, income FROM users WHERE id = ?", (user_id,))
    user = c.fetchone()
    conn.close()
    
    if user:
        return {
            'id': user[0],
            'username': user[1],
            'email': user[2],
            'income': user[3]
        }
    return None

def update_user_income(user_id, income):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    c.execute("UPDATE users SET income = ? WHERE id = ?", (income, user_id))
    conn.commit()
    conn.close()

# Subject management functions
def add_subject(user_id, name, marks, max_marks=100.0):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    percentage = (marks / max_marks) * 100
    
    # Calculate priority
    if percentage < 60:
        priority = 'High Priority'
    elif percentage < 75:
        priority = 'Moderate Priority'
    else:
        priority = 'Low Priority'
    
    c.execute("""
    INSERT INTO subjects (user_id, name, marks, max_marks, priority)
    VALUES (?, ?, ?, ?, ?)
    """, (user_id, name, marks, max_marks, priority))
    
    conn.commit()
    conn.close()
    
    # Update timetable
    generate_timetable(user_id)

def update_subject(subject_id, name, marks, max_marks=100.0):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    # Get user_id
    c.execute("SELECT user_id FROM subjects WHERE id = ?", (subject_id,))
    user_id = c.fetchone()[0]
    
    percentage = (marks / max_marks) * 100
    
    # Calculate priority
    if percentage < 60:
        priority = 'High Priority'
    elif percentage < 75:
        priority = 'Moderate Priority'
    else:
        priority = 'Low Priority'
    
    c.execute("""
    UPDATE subjects 
    SET name = ?, marks = ?, max_marks = ?, priority = ?, updated_at = CURRENT_TIMESTAMP
    WHERE id = ?
    """, (name, marks, max_marks, priority, subject_id))
    
    conn.commit()
    conn.close()
    
    # Update timetable
    generate_timetable(user_id)

def delete_subject(subject_id):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    # Get user_id
    c.execute("SELECT user_id FROM subjects WHERE id = ?", (subject_id,))
    user_id = c.fetchone()[0]
    
    c.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    conn.commit()
    conn.close()
    
    # Update timetable
    generate_timetable(user_id)

def get_subjects(user_id):
    conn = sqlite3.connect('student_manager.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    c.execute("""
    SELECT id, name, marks, max_marks, priority, created_at, updated_at
    FROM subjects
    WHERE user_id = ?
    ORDER BY priority, name
    """, (user_id,))
    
    subjects = [dict(row) for row in c.fetchall()]
    conn.close()
    
    return subjects

# Expense management functions
def add_expense(user_id, category, amount, description="", date=None):
    if date is None:
        date = datetime.now().strftime('%Y-%m-%d')
    
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    c.execute("""
    INSERT INTO expenses (user_id, category, amount, description, date)
    VALUES (?, ?, ?, ?, ?)
    """, (user_id, category, amount, description, date))
    
    conn.commit()
    conn.close()

def get_expenses(user_id, start_date=None, end_date=None):
    conn = sqlite3.connect('student_manager.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    query = "SELECT id, category, amount, description, date FROM expenses WHERE user_id = ?"
    params = [user_id]
    
    if start_date:
        query += " AND date >= ?"
        params.append(start_date)
    
    if end_date:
        query += " AND date <= ?"
        params.append(end_date)
    
    query += " ORDER BY date DESC"
    c.execute(query, params)
    
    expenses = [dict(row) for row in c.fetchall()]
    conn.close()
    
    return expenses

def delete_expense(expense_id):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    c.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    conn.commit()
    conn.close()

# Timetable management functions
def generate_timetable(user_id):
    conn = sqlite3.connect('student_manager.db')
    c = conn.cursor()
    
    # Delete existing timetable
    c.execute("DELETE FROM timetables WHERE user_id = ?", (user_id,))
    conn.commit()
    
    # Get subjects
    c.execute("SELECT name, priority FROM subjects WHERE user_id = ?", (user_id,))
    subjects = c.fetchall()
    
    if not subjects:
        conn.close()
        return
    
    # Weight subjects based on priority
    weight_map = {
        'High Priority': 3,
        'Moderate Priority': 2,
        'Low Priority': 1
    }
    
    subject_weights = [(name, weight_map[priority]) for name, priority in subjects]
    total_weight = sum(w for _, w in subject_weights)
    
    # Study slots per day (assuming 4 hours of study time per day)
    total_slots = 8  # 30-minute slots
    
    days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
    
    for day in days:
        schedule = []
        start_time = datetime.strptime("16:00", "%H:%M")  # Start at 4 PM
        
        # Distribute slots based on weights
        remaining_slots = total_slots
        allocated_subjects = []
        
        # First pass: allocate minimum slots
        for subject_name, weight in subject_weights:
            min_slots = max(1, int(weight / total_weight * total_slots * 0.5))
            allocated_subjects.extend([subject_name] * min_slots)
            remaining_slots -= min_slots
            
        # Second pass: allocate remaining slots based on priority
        while remaining_slots > 0 and subject_weights:
            # Choose subject with highest weight that hasn't been fully allocated
            subject_name, _ = max(subject_weights, key=lambda x: x[1])
            allocated_subjects.append(subject_name)
            remaining_slots -= 1
            
            # Reduce this subject's priority for next allocation
            subject_idx = next((i for i, (s, _) in enumerate(subject_weights) if s == subject_name), None)
            if subject_idx is not None:
                subject_weights[subject_idx] = (subject_name, subject_weights[subject_idx][1] * 0.8)
            
        # Shuffle subjects to avoid monotony but keep priority distribution
        np.random.shuffle(allocated_subjects)
        
        # Create schedule with time slots
        for i in range(len(allocated_subjects)):
            slot_time = start_time + timedelta(minutes=30 * i)
            end_time = slot_time + timedelta(minutes=30)
            
            schedule.append({
                'time': slot_time.strftime("%H:%M") + " - " + end_time.strftime("%H:%M"),
                'subject': allocated_subjects[i]
            })
            
        # Save timetable to database
        c.execute("""
        INSERT INTO timetables (user_id, day, schedule, generated_on)
        VALUES (?, ?, ?, CURRENT_TIMESTAMP)
        """, (user_id, day, json.dumps(schedule)))
        
    conn.commit()
    conn.close()

def get_timetable(user_id):
    conn = sqlite3.connect('student_manager.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    c.execute("SELECT day, schedule FROM timetables WHERE user_id = ?", (user_id,))
    result = c.fetchall()
    conn.close()
    
    timetable = {}
    for day, schedule in result:
        timetable[day] = json.loads(schedule)
    
    return timetable

# Analysis and visualization functions
def analyze_subjects(subjects):
    if not subjects:
        return {
            'total': 0,
            'high_priority': 0,
            'moderate_priority': 0,
            'low_priority': 0,
            'avg_score': 0
        }
    
    high_priority = len([s for s in subjects if s['priority'] == 'High Priority'])
    moderate_priority = len([s for s in subjects if s['priority'] == 'Moderate Priority'])
    low_priority = len([s for s in subjects if s['priority'] == 'Low Priority'])
    
    percentages = [(s['marks'] / s['max_marks']) * 100 for s in subjects]
    avg_score = sum(percentages) / len(percentages) if percentages else 0
    
    return {
        'total': len(subjects),
        'high_priority': high_priority,
        'moderate_priority': moderate_priority,
        'low_priority': low_priority,
        'avg_score': avg_score
    }

def plot_academic_performance(subjects):
    if not subjects:
        return None
    
    names = [s['name'] for s in subjects]
    percentages = [(s['marks'] / s['max_marks']) * 100 for s in subjects]
    colors = ['#ff6961' if p < 60 else '#77dd77' if p > 75 else '#fdfd96' for p in percentages]
    
    fig = px.bar(
        x=names,
        y=percentages,
        title='Academic Performance',
        labels={'x': 'Subjects', 'y': 'Percentage (%)'},
        color=percentages,
        color_continuous_scale=['red', 'yellow', 'green'],
        range_color=[0, 100]
    )
    
    fig.add_hline(y=60, line_dash="dash", line_color="red", opacity=0.3)
    fig.add_hline(y=75, line_dash="dash", line_color="green", opacity=0.3)
    
    return fig

def analyze_expenses(expenses, user_income=0):
    if not expenses:
        return {
            'total': 0,
            'avg_daily': 0,
            'categories': {},
            'highest_category': None,
            'monthly_total': 0
        }
    
    # Calculate total
    total = sum(e['amount'] for e in expenses)
    
    # Group by category
    categories = {}
    for expense in expenses:
        if expense['category'] in categories:
            categories[expense['category']] += expense['amount']
        else:
            categories[expense['category']] = expense['amount']
    
    # Get highest spending category
    highest_category = max(categories.items(), key=lambda x: x[1]) if categories else None
    
    # Calculate average daily spending
    dates = list(set(e['date'] for e in expenses))
    date_range = (max(datetime.strptime(d, '%Y-%m-%d') for d in dates) - 
                 min(datetime.strptime(d, '%Y-%m-%d') for d in dates)).days + 1
    avg_daily = total / max(1, date_range)
    
    # Calculate monthly total
    today = datetime.now()
    month_start = today.replace(day=1).strftime('%Y-%m-%d')
    month_expenses = [e for e in expenses if e['date'] >= month_start]
    monthly_total = sum(e['amount'] for e in month_expenses)
    
    return {
        'total': total,
        'avg_daily': avg_daily,
        'categories': categories,
        'highest_category': highest_category,
        'monthly_total': monthly_total
    }

def plot_expense_categories(categories):
    if not categories:
        return None
    
    labels = list(categories.keys())
    values = list(categories.values())
    
    fig = px.pie(
        values=values,
        names=labels,
        title='Expenses by Category',
        hole=0.3
    )
    
    return fig

def plot_expense_trend(expenses):
    if not expenses:
        return None
    
    # Group by date
    dates = {}
    for expense in expenses:
        date = expense['date']
        if date in dates:
            dates[date] += expense['amount']
        else:
            dates[date] = expense['amount']
    
    # Sort by date
    sorted_dates = sorted(dates.items(), key=lambda x: datetime.strptime(x[0], '%Y-%m-%d'))
    
    x = [d for d, _ in sorted_dates]
    y = [a for _, a in sorted_dates]
    
    fig = px.line(
        x=x,
        y=y,
        title='Daily Spending Trend',
        labels={'x': 'Date', 'y': 'Amount'},
        markers=True
    )
    
    return fig

def generate_spending_tips(expenses, income=0):
    if not expenses:
        return ["Start logging your expenses to get personalized spending tips!"]
    
    tips = []
    
    # Group by category
    categories = {}
    for expense in expenses:
        if expense['category'] in categories:
            categories[expense['category']] += expense['amount']
        else:
            categories[expense['category']] = expense['amount']
    
    # Find top spending category
    if categories:
        top_category = max(categories.items(), key=lambda x: x[1])
        tips.append(f"Your highest spending category is {top_category[0]}. Consider setting a budget for this category.")
    
    # Check frequency of expenses
    today = datetime.now()
    week_ago = (today - timedelta(days=7)).strftime('%Y-%m-%d')
    recent_expenses = [e for e in expenses if e['date'] >= week_ago]
    
    if len(recent_expenses) > 10:
        tips.append("You've had many transactions this week. Try to limit small purchases that add up.")
    
    # Check income vs expenses
    total_expense = sum(e['amount'] for e in expenses)
    
    # Calculate monthly expense estimate
    dates = list(set(e['date'] for e in expenses))
    if len(dates) > 1:
        date_range = (max(datetime.strptime(d, '%Y-%m-%d') for d in dates) - 
                     min(datetime.strptime(d, '%Y-%m-%d') for d in dates)).days
        monthly_expense = total_expense / max(1, date_range) * 30
        
        if income > 0 and monthly_expense > income * 0.8:
            tips.append("Your expenses are approaching your income level. Consider cutting back on non-essential spending.")
    
    # Add general tips
    tips.append("Try the 50/30/20 rule: 50% for needs, 30% for wants, and 20% for savings.")
    tips.append("Track cash expenses too - they can be forgotten easily but add up quickly.")
    
    return tips

def generate_budget_plan(expenses, income):
    if not expenses or income <= 0:
        return None
    
    # Calculate monthly expense
    dates = list(set(e['date'] for e in expenses))
    if len(dates) < 7:  # Not enough data
        return {
            'message': 'Add more expense data (at least a week) to generate a personalized budget plan.'
        }
    
    date_range = (max(datetime.strptime(d, '%Y-%m-%d') for d in dates) - 
                 min(datetime.strptime(d, '%Y-%m-%d') for d in dates)).days
    monthly_expense = sum(e['amount'] for e in expenses) / max(1, date_range) * 30
    
    # Group by category
    categories = {}
    for expense in expenses:
        if expense['category'] in categories:
            categories[expense['category']] += expense['amount']
        else:
            categories[expense['category']] = expense['amount']
    
    # Calculate category percentages
    total = sum(categories.values())
    category_percentages = {cat: (amount / total) for cat, amount in categories.items()}
    
    # Create budget plan
    budget = {}
    
    # Essential categories (examples)
    essential_categories = ['Groceries', 'Housing', 'Transportation', 'Utilities', 'Education']
    
    # Calculate recommended budgets
    # 50-30-20 rule
    needs = income * 0.5
    wants = income * 0.3
    savings = income * 0.2
    
    # Distribute based on current spending patterns but adjusted to 50-30-20
    current_needs = sum(categories.get(cat, 0) for cat in essential_categories)
    current_wants = total - current_needs
    
    # Allocate budget for each category
    for cat, amount in categories.items():
        if cat in essential_categories:
            # Adjust needs proportionally
            if current_needs > 0:
                budget[cat] = needs * (amount / current_needs)
            else:
                budget[cat] = needs / len([c for c in categories.keys() if c in essential_categories]) if [c for c in categories.keys() if c in essential_categories] else needs / len(essential_categories)
        else:
            # Adjust wants proportionally
            if current_wants > 0:
                budget[cat] = wants * (amount / current_wants)
            else:
                non_essential = [c for c in categories.keys() if c not in essential_categories]
                budget[cat] = wants / len(non_essential) if non_essential else wants / len(categories)
    
    # Add savings category
    budget['Savings'] = savings
    
    return {
        'monthly_income': income,
        'recommended_budget': budget,
        'current_expenses': categories,
        'savings_percentage': (savings / income) * 100
    }

# App UI sections
def login_page():
    st.title("Student Manager")
    st.subheader("Login")
    
    col1, col2 = st.columns(2)
    
    with col1:
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        
        if st.button("Login"):
            if not username or not password:
                st.error("Please fill in all fields")
            else:
                user = login_user(username, password)
                if user:
                    st.session_state['user_id'] = user[0]
                    st.session_state['username'] = user[1]
                    st.session_state['authenticated'] = True
                    st.success("Login successful!")
                    st.rerun()
                else:
                    st.error("Invalid username or password")
    
    with col2:
        st.info("Don't have an account? Register below.")
        reg_username = st.text_input("New Username")
        reg_email = st.text_input("Email")
        reg_password = st.text_input("New Password", type="password")
        reg_confirm = st.text_input("Confirm Password", type="password")
        reg_income = st.number_input("Monthly Income (optional)", min_value=0.0, step=100.0)
        
        if st.button("Register"):
            if not reg_username or not reg_email or not reg_password or not reg_confirm:
                st.error("Please fill in all required fields")
            elif reg_password != reg_confirm:
                st.error("Passwords do not match")
            else:
                success = register_user(reg_username, reg_email, reg_password, reg_income)
                if success:
                    st.success("Registration successful! Please login.")
                else:
                    st.error("Username or email already exists")
                    
def sidebar_menu():
    user_info = get_user_info(st.session_state['user_id'])
    
    st.sidebar.title(f"Welcome, {st.session_state['username']}!")
    
    menu = st.sidebar.radio("Navigation", [
        "Dashboard",
        "Academic Tracker",
        "Weekly Timetable",
        "Expense Tracker",
        "Budget Planner",
        "Settings"
    ])
    
    if st.sidebar.button("Logout"):
        st.session_state['authenticated'] = False
        st.session_state['user_id'] = None
        st.session_state['username'] = None
        st.rerun()
        
    return menu, user_info

def dashboard_page(user_info):
    st.title("Dashboard")
    
    # Get data
    subjects = get_subjects(st.session_state['user_id'])
    expenses = get_expenses(st.session_state['user_id'])
    
    # Create summary cards
    col1, col2, col3 = st.columns(3)
    
    with col1:
        subject_stats = analyze_subjects(subjects)
        st.metric("Subjects", subject_stats['total'])
        st.progress(1 - (subject_stats['high_priority'] / max(1, subject_stats['total'])))
        st.caption(f"High Priority Subjects: {subject_stats['high_priority']}")
        
    with col2:
        expense_stats = analyze_expenses(expenses, user_info['income'])
        st.metric("Monthly Expenses", f"₹{expense_stats['monthly_total']:.2f}")
        if user_info['income'] > 0:
            expense_ratio = min(1.0, expense_stats['monthly_total'] / user_info['income'])
            st.progress(expense_ratio)
            st.caption(f"₹{expense_stats['monthly_total']:.2f} / ₹{user_info['income']:.2f}")
        else:
            st.progress(0)
            st.caption("No income set")
            
    with col3:
        if subject_stats['total'] > 0:
            st.metric("Average Score", f"{subject_stats['avg_score']:.1f}%")
            st.progress(min(1.0, subject_stats['avg_score'] / 100))
            
            if subject_stats['avg_score'] < 60:
                st.caption("⚠️ Needs improvement")
            elif subject_stats['avg_score'] < 75:
                st.caption("⚡ Getting there")
            else:
                st.caption("🌟 Excellent work!")
        else:
            st.metric("Average Score", "N/A")
            st.progress(0)
            st.caption("No subjects added yet")
    
    # Academic performance chart
    st.subheader("Academic Performance")
    if subjects:
        fig = plot_academic_performance(subjects)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("Add subjects to see your academic performance chart")
    
    # Expense analysis 
    st.subheader("Financial Overview")
    if expenses:
        col1, col2 = st.columns(2)
        
        with col1:
            fig = plot_expense_categories(expense_stats['categories'])
            st.plotly_chart(fig, use_container_width=True)
            
        with col2:
            fig = plot_expense_trend(expenses)
            st.plotly_chart(fig, use_container_width=True)
            
        st.subheader("Spending Tips")
        tips = generate_spending_tips(expenses, user_info['income'])
        for tip in tips:
            st.markdown(f"- {tip}")
    else:
        st.info("Add expenses to see your financial overview")

def academics_page():
    st.title("Academic Tracker")
    
    # Get subjects
    subjects = get_subjects(st.session_state['user_id'])
    
    # Add new subject form
    with st.expander("Add New Subject", expanded=not subjects):
        col1, col2, col3 = st.columns(3)
        
        with col1:
            subject_name = st.text_input("Subject Name")
        
        with col2:
            marks = st.number_input("Marks Obtained", min_value=0.0, max_value=1000.0, step=1.0)
            
        with col3:
            max_marks = st.number_input("Maximum Marks", min_value=1.0, max_value=1000.0, value=100.0, step=1.0)
            
        if st.button("Add Subject"):
            if not subject_name:
                st.error("Please enter a subject name")
            else:
                add_subject(st.session_state['user_id'], subject_name, marks, max_marks)
                st.success(f"Subject '{subject_name}' added successfully!")
                st.rerun()
    
    # Display subjects table
    if subjects:
        st.subheader("Your Subjects")
        
        # Convert to DataFrame for easier display
        df = pd.DataFrame(subjects)
        df['percentage'] = (df['marks'] / df['max_marks']) * 100
        df = df[['id', 'name', 'marks', 'max_marks', 'percentage', 'priority']]
        
        # Add color to priority
        def color_priority(val):
            if val == 'High Priority':
                return 'background-color: #ffcccc'
            elif val == 'Moderate Priority':
                return 'background-color: #ffffcc'
            else:
                return 'background-color: #ccffcc'
        
        # Display styled dataframe
        st.dataframe(df.style.applymap(color_priority, subset=['priority']), hide_index=True)
        
        # Academic performance chart
        st.subheader("Performance Analysis")
        fig = plot_academic_performance(subjects)
        st.plotly_chart(fig, use_container_width=True)
        
        # Edit/Delete subject
        st.subheader("Update Subject")
        col1, col2 = st.columns(2)
        
        with col1:
            selected_subject = st.selectbox(
                "Select subject to update",
                options=[s['name'] for s in subjects],
                key="update_subject"
            )
            
            subject = next((s for s in subjects if s['name'] == selected_subject), None)
            
            if subject:
                edit_name = st.text_input("Subject Name", value=subject['name'])
                edit_marks = st.number_input("Marks", value=float(subject['marks']), step=1.0)
                edit_max = st.number_input("Max Marks", value=float(subject['max_marks']), step=1.0)
                
                if st.button("Update Subject"):
                    update_subject(subject['id'], edit_name, edit_marks, edit_max)
                    st.success(f"Subject updated successfully!")
                    st.rerun()
        
        with col2:
            delete_subject_name = st.selectbox(
                "Select subject to delete",
                options=[s['name'] for s in subjects],
                key="delete_subject"
            )
            
            subject_to_delete = next((s for s in subjects if s['name'] == delete_subject_name), None)
            
            if subject_to_delete and st.button("Delete Subject", type="primary", key="confirm_delete"):
                delete_subject(subject_to_delete['id'])
                st.success(f"Subject deleted successfully!")
                st.rerun()
    else:
        st.info("Add subjects to start tracking your academic performance")

def timetable_page():
    st.title("Weekly Timetable")
    
    # Get subjects and timetable
    subjects = get_subjects(st.session_state['user_id'])
    timetable = get_timetable(st.session_state['user_id'])
    
    if not subjects:
        st.warning("Please add subjects in the Academic Tracker to generate a timetable")
        if st.button("Go to Academic Tracker"):
            st.rerun()
        return
    
    # Regenerate timetable button
    if st.button("Regenerate Timetable"):
        generate_timetable(st.session_state['user_id'])
        st.success("Timetable regenerated successfully!")
        st.rerun()
    
    # Display timetable
    if timetable:
        days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday']
        
        tab1, tab2 = st.tabs(["Calendar View", "Daily View"])
        
        with tab1:
            # Create a weekly calendar view
            calendar_data = []
            
            for day in days:
                if day in timetable:
                    for slot in timetable[day]:
                        calendar_data.append({
                            'Day': day,
                            'Time': slot['time'],
                            'Subject': slot['subject']
                        })
            
            if calendar_data:
                calendar_df = pd.DataFrame(calendar_data)
                pivot_df = calendar_df.pivot(index='Time', columns='Day', values='Subject')
                
                # Reorder columns to match days of week
                pivot_df = pivot_df[days]
                
                st.dataframe(pivot_df, use_container_width=True)
            else:
                st.info("No timetable data available")
        
        with tab2:
            # Create a daily view with tabs
            day_tabs = st.tabs(days)
            
            for i, day in enumerate(days):
                with day_tabs[i]:
                    if day in timetable and timetable[day]:
                        for slot in timetable[day]:
                            subject = slot['subject']
                            time = slot['time']
                            
                            # Get priority color
                            subject_info = next((s for s in subjects if s['name'] == subject), None)
                            priority = subject_info['priority'] if subject_info else 'Moderate Priority'
                            
                            if priority == 'High Priority':
                                color = '#ffcccc'
                            elif priority == 'Moderate Priority':
                                color = '#ffffcc'
                            else:
                                color = '#ccffcc'
                            
                            st.markdown(
                                f"""
                                <div style="padding: 10px; border-radius: 5px; margin-bottom: 10px; background-color: {color}">
                                <h3 style="margin:0">{time}</h3>
                                <p style="margin:0; font-size: 18px">{subject}</p>
                                </div>
                                """,
                                unsafe_allow_html=True
                            )
                    else:
                        st.info(f"No schedule for {day}")
    else:
        if subjects:
            st.info("Generating timetable based on your subjects...")
            generate_timetable(st.session_state['user_id'])
            st.rerun()
        else:
            st.warning("Please add subjects to generate a timetable")

def expenses_page():
    st.title("Expense Tracker")
    
    # Get user info and expenses
    user_info = get_user_info(st.session_state['user_id'])
    
    # Add expense form
    with st.expander("Add New Expense", expanded=True):
        col1, col2, col3 = st.columns(3)
        
        with col1:
            categories = [
                "Groceries", "Housing", "Transportation", "Utilities", 
                "Entertainment", "Food", "Education", "Shopping", "Healthcare", "Other"
            ]
            category = st.selectbox("Category", categories)
            
        with col2:
            amount = st.number_input("Amount", min_value=0.01, step=0.01)
            
        with col3:
            date = st.date_input("Date", value=datetime.now())
            
        description = st.text_input("Description (optional)")
        
        if st.button("Add Expense"):
            if amount <= 0:
                st.error("Please enter a valid amount")
            else:
                add_expense(
                    st.session_state['user_id'], 
                    category, 
                    amount, 
                    description, 
                    date.strftime('%Y-%m-%d')
                )
                st.success("Expense added successfully!")
                st.rerun()
    
    # Filter expenses
    st.subheader("Filter Expenses")
    col1, col2 = st.columns(2)
    
    with col1:
        start_date = st.date_input(
            "Start Date", 
            value=(datetime.now() - timedelta(days=30)).replace(day=1)
        )
        
    with col2:
        end_date = st.date_input(
            "End Date",
            value=datetime.now()
        )
        
    # Get filtered expenses
    expenses = get_expenses(
        st.session_state['user_id'],
        start_date.strftime('%Y-%m-%d'),
        end_date.strftime('%Y-%m-%d')
    )
    
    # Display expenses
    if expenses:
        st.subheader("Your Expenses")
        
        # Convert to DataFrame
        df = pd.DataFrame(expenses)
        df = df[['date', 'category', 'amount', 'description']]
        
        # Display expenses table
        st.dataframe(df, use_container_width=True)
        
        # Display expense statistics
        expense_stats = analyze_expenses(expenses, user_info['income'])
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("Total Expenses", f"₹{expense_stats['total']:.2f}")
            
        with col2:
            st.metric("Average Daily", f"₹{expense_stats['avg_daily']:.2f}")
            
        with col3:
            if expense_stats['highest_category']:
                st.metric("Highest Category", f"{expense_stats['highest_category'][0]}: ₹{expense_stats['highest_category'][1]:.2f}")
        
        # Expense visualizations
        col1, col2 = st.columns(2)
        
        with col1:
            fig = plot_expense_categories(expense_stats['categories'])
            st.plotly_chart(fig, use_container_width=True)
            
        with col2:
            fig = plot_expense_trend(expenses)
            st.plotly_chart(fig, use_container_width=True)
        
        # Delete expense functionality
        st.subheader("Manage Expenses")
        if len(expenses) > 0:
            expense_to_delete = st.selectbox(
                "Select expense to delete",                options=[f"{e['date']} - {e['category']}: ₹{e['amount']:.2f}" for e in expenses],
                key="delete_expense"
            )
            
            if st.button("Delete Selected Expense", type="primary"):
                selected_id = expenses[[i for i, e in enumerate(expenses) if f"{e['date']} - {e['category']}: ₹{e['amount']:.2f}" == expense_to_delete][0]['id']]
                delete_expense(selected_id)
                st.success("Expense deleted successfully!")
                st.rerun()
    else:
        st.info("No expenses found for the selected period")
        
    # Spending tips section
    if expenses:
        st.subheader("Spending Tips")
        tips = generate_spending_tips(expenses, user_info['income'])
        for tip in tips:
            st.markdown(f"- {tip}")

def budget_page():
    st.title("Budget Planner")
    
    # Get user info and expenses
    user_info = get_user_info(st.session_state['user_id'])
    expenses = get_expenses(st.session_state['user_id'])
    
    # Update income section
    with st.expander("Update Income", expanded=True):
        new_income = st.number_input(
            "Monthly Income", 
            min_value=0.0, 
            step=100.0, 
            value=float(user_info['income'])
        )
        
        if st.button("Update Income"):
            update_user_income(st.session_state['user_id'], new_income)
            st.success("Income updated successfully!")
            st.rerun()
    
    # Generate budget plan
    if user_info['income'] > 0:
        st.subheader("Budget Plan")
        
        budget_plan = generate_budget_plan(expenses, user_info['income'])
        
        if budget_plan and 'recommended_budget' in budget_plan:
            # Display budget summary
            col1, col2 = st.columns(2)
            
            with col1:
                st.metric("Monthly Income", f"₹{user_info['income']:.2f}")
                
            with col2:
                st.metric("Recommended Savings", f"₹{budget_plan['recommended_budget'].get('Savings', 0):.2f} ({budget_plan['savings_percentage']:.1f}%)")
            
            # Create budget vs actual comparison
            budget_df = pd.DataFrame({
                'Category': list(budget_plan['recommended_budget'].keys()),
                'Budgeted': list(budget_plan['recommended_budget'].values()),
                'Actual': [budget_plan['current_expenses'].get(cat, 0) for cat in budget_plan['recommended_budget'].keys()]
            })
            
            # Calculate difference
            budget_df['Difference'] = budget_df['Budgeted'] - budget_df['Actual']
            
            # Display budget table
            st.dataframe(budget_df, use_container_width=True)
            
            # Visual comparison
            fig = go.Figure()
            
            fig.add_trace(go.Bar(
                x=budget_df['Category'],
                y=budget_df['Budgeted'],
                name='Budgeted',
                marker_color='#636EFA'
            ))
            
            fig.add_trace(go.Bar(
                x=budget_df['Category'],
                y=budget_df['Actual'],
                name='Actual',
                marker_color='#EF553B'
            ))
            
            fig.update_layout(
                title='Budget vs Actual Spending',
                barmode='group',
                xaxis_title='Category',
                yaxis_title='Amount (₹)'
            )
            
            st.plotly_chart(fig, use_container_width=True)
            
            # Budget tips
            st.subheader("Budgeting Tips")
            st.markdown("""
            - **50/30/20 Rule**: 
              - 50% of income for needs (housing, utilities, groceries)
              - 30% for wants (entertainment, dining out)
              - 20% for savings and debt repayment
            - Track your spending regularly to stay on budget
            - Adjust categories as needed based on your priorities
            """)
        else:
            st.info("Add more expense data (at least a week's worth) to generate a personalized budget plan")
    else:
        st.warning("Please set your monthly income to enable budget planning")

def settings_page(user_info):
    st.title("Settings")
    
    st.subheader("Account Information")
    st.write(f"Username: {user_info['username']}")
    st.write(f"Email: {user_info['email']}")
    
    st.subheader("Update Password")
    with st.form("password_form"):
        current_password = st.text_input("Current Password", type="password")
        new_password = st.text_input("New Password", type="password")
        confirm_password = st.text_input("Confirm New Password", type="password")
        
        if st.form_submit_button("Update Password"):
            if not current_password or not new_password or not confirm_password:
                st.error("Please fill in all fields")
            elif new_password != confirm_password:
                st.error("New passwords do not match")
            else:
                # Verify current password
                conn = sqlite3.connect('student_manager.db')
                c = conn.cursor()
                
                c.execute("SELECT password_hash FROM users WHERE id = ?", (user_info['id'],))
                current_hash = c.fetchone()[0]
                
                if hash_password(current_password) == current_hash:
                    # Update password
                    new_hash = hash_password(new_password)
                    c.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_hash, user_info['id']))
                    conn.commit()
                    st.success("Password updated successfully!")
                else:
                    st.error("Current password is incorrect")
                
                conn.close()
    
    st.subheader("Data Management")
    if st.button("Export Data"):
        # Export all user data as JSON
        data = {
            'user_info': user_info,
            'subjects': get_subjects(st.session_state['user_id']),
            'expenses': get_expenses(st.session_state['user_id']),
            'timetable': get_timetable(st.session_state['user_id'])
        }
        
        json_data = json.dumps(data, indent=2)
        
        st.download_button(
            label="Download Data",
            data=json_data,
            file_name=f"student_manager_data_{datetime.now().strftime('%Y%m%d')}.json",
            mime="application/json"
        )
    
    if st.button("Delete Account", type="primary"):
        st.warning("This will permanently delete all your data. Are you sure?")
        if st.button("Confirm Delete Account"):
            conn = sqlite3.connect('student_manager.db')
            c = conn.cursor()
            
            # Delete all user data
            c.execute("DELETE FROM users WHERE id = ?", (user_info['id'],))
            c.execute("DELETE FROM subjects WHERE user_id = ?", (user_info['id'],))
            c.execute("DELETE FROM expenses WHERE user_id = ?", (user_info['id'],))
            c.execute("DELETE FROM timetables WHERE user_id = ?", (user_info['id'],))
            
            conn.commit()
            conn.close()
            
            st.session_state['authenticated'] = False
            st.session_state['user_id'] = None
            st.session_state['username'] = None
            st.success("Account deleted successfully. You will be logged out.")
            st.rerun()

# Main app function
def main():
    # Initialize database
    init_db()
    
    # Check authentication
    if 'authenticated' not in st.session_state:
        st.session_state['authenticated'] = False
    
    if not st.session_state['authenticated']:
        login_page()
    else:
        menu, user_info = sidebar_menu()
        
        if menu == "Dashboard":
            dashboard_page(user_info)
        elif menu == "Academic Tracker":
            academics_page()
        elif menu == "Weekly Timetable":
            timetable_page()
        elif menu == "Expense Tracker":
            expenses_page()
        elif menu == "Budget Planner":
            budget_page()
        elif menu == "Settings":
            settings_page(user_info)

if __name__ == "__main__":
    main()