
# Build in Libriries 
from sqlalchemy import create_engine
from urllib.parse import quote_plus

# My classes 
from config import Config

cfg = Config()

class BuildEngine:
    def __init__(self):
        
        # ---------- SQLAlchemy engine (SQL Server via ODBC) ----------

        ODBC = (
            "DRIVER={ODBC Driver 18 for SQL Server};"
            f"SERVER={cfg.host};"
            f"DATABASE={cfg.database};"
            f"UID={cfg.user};"
            f"PWD={cfg.password};"
            "Encrypt=no;"
            "TrustServerCertificate=yes"
        )

        
        self.engine = create_engine(f"mssql+pyodbc:///?odbc_connect={quote_plus(ODBC)}", pool_pre_ping=True)

