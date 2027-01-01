#!/usr/bin/env python3
"""
Seed script for EcoGen-AI multi-user platform.
Creates a default company, admin user, and sample employees.
"""

import hashlib
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

# Database setup
DB_URL = "sqlite:///./ecogen.db"
engine = create_engine(DB_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)

def seed_database():
    db = SessionLocal()
    try:
        # Create roles if they don't exist
        db.execute(text("""
            INSERT OR IGNORE INTO roles (id, name) VALUES
            (1, 'admin'),
            (2, 'employee')
        """))

        # Create default company if it doesn't exist
        company = db.execute(text("SELECT id FROM companies LIMIT 1")).first()

        if not company:
            db.execute(text("INSERT INTO companies (id, name) VALUES (1, 'EcoGen AI Company')"))
            company_id = 1
        else:
            company_id = company[0]

        # Get role IDs
        admin_role = db.execute(text("SELECT id FROM roles WHERE name = 'admin'")).first()
        admin_role_id = admin_role[0] if admin_role else 1

        employee_role = db.execute(text("SELECT id FROM roles WHERE name = 'employee'")).first()
        employee_role_id = employee_role[0] if employee_role else 2

        # Create admin user
        admin_password_hash = hashlib.sha256("admin123".encode()).hexdigest()
        db.execute(text("""
            INSERT OR IGNORE INTO users (id, email, password_hash, company_id, role_id, first_name, last_name)
            VALUES (1, 'admin@ecogen.ai', :password_hash, :company_id, :role_id, 'Admin', 'User')
        """), {
            "password_hash": admin_password_hash,
            "company_id": company_id,
            "role_id": admin_role_id
        })

        # Create sample employees
        employees = [
            (2, "john.doe@ecogen.ai", "john123", "John", "Doe"),
            (3, "jane.smith@ecogen.ai", "jane123", "Jane", "Smith"),
            (4, "mike.jones@ecogen.ai", "mike123", "Mike", "Jones"),
            (5, "sarah.wong@ecogen.ai", "sarah123", "Sarah", "Wong"),
            (6, "david.lee@ecogen.ai", "david123", "David", "Lee"),
        ]

        for emp_id, email, password, first_name, last_name in employees:
            password_hash = hashlib.sha256(password.encode()).hexdigest()
            db.execute(text("""
                INSERT OR IGNORE INTO users (id, email, password_hash, company_id, role_id, first_name, last_name)
                VALUES (:id, :email, :password_hash, :company_id, :role_id, :first_name, :last_name)
            """), {
                "id": emp_id,
                "email": email,
                "password_hash": password_hash,
                "company_id": company_id,
                "role_id": employee_role_id,
                "first_name": first_name,
                "last_name": last_name
            })

        db.commit()
        print("✓ Database seeded successfully!")
        print(f"  - Company: EcoGen AI Company (id: {company_id})")
        print(f"  - Admin: admin@ecogen.ai (password: admin123)")
        print(f"  - Employees: {len(employees)} users created")
        print("\nDefault login credentials:")
        print("  Admin: admin@ecogen.ai / admin123")
        for i, (_, email, pw, fn, ln) in enumerate(employees, 1):
            print(f"  Employee {i}: {email} / {pw}")

    finally:
        db.close()

if __name__ == "__main__":
    seed_database()