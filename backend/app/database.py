import os
import re
from sqlalchemy import create_engine, text
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./crm.db")

# Automatically create the MySQL database if it doesn't exist
if DATABASE_URL.startswith("mysql"):
    try:
        # Extract base server connection string and database name
        match = re.match(r'(mysql\+pymysql://[^/]+)/([^?#]+)', DATABASE_URL)
        if match:
            server_url = match.group(1)
            db_name = match.group(2)
            
            # Connect to server without database specified to run CREATE DATABASE
            temp_engine = create_engine(server_url)
            with temp_engine.connect() as conn:
                # Execute database creation inside a transaction block
                conn.execute(text(f"CREATE DATABASE IF NOT EXISTS `{db_name}`"))
                conn.commit()
            temp_engine.dispose()
            print(f"Verified or created database '{db_name}' successfully.")
    except Exception as e:
        print(f"Auto-database creation helper warning: {str(e)}")

# Adjust connection arguments if SQLite is used
connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
