import os
import sqlite3
import datetime
from typing import Optional
from mcp.server.mcpserver import MCPServer

# Initialize MCP Server
app = MCPServer("modular-mcp-server")

DB_PATH = os.path.join(os.path.dirname(__file__), "app_data.db")

def init_sample_db():
    """Initializes a sample SQLite database with demo data."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS inventory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            stock_quantity INTEGER NOT NULL
        )
    """)
    
    # Check if empty, populate with seed data
    cursor.execute("SELECT COUNT(*) FROM inventory")
    if cursor.fetchone()[0] == 0:
        seed_items = [
            ("Wireless Mechanical Keyboard", "Electronics", 99.99, 45),
            ("Ergonomic Mesh Chair", "Furniture", 249.50, 12),
            ("Noise-Cancelling Headphones", "Electronics", 179.99, 28),
            ("USB-C Hub Multiport Adapter", "Accessories", 39.99, 85),
            ("Standing Desk Converter", "Furniture", 159.00, 8),
            ("Ultra-Wide 34-inch Monitor", "Electronics", 499.00, 15),
        ]
        cursor.executemany(
            "INSERT INTO inventory (item_name, category, price, stock_quantity) VALUES (?, ?, ?, ?)",
            seed_items
        )
        conn.commit()
    conn.close()

# Initialize DB on module load
init_sample_db()


@app.tool()
def get_current_time(timezone_offset_hours: Optional[float] = 0.0) -> str:
    """Returns the current date and time with an optional UTC timezone offset in hours."""
    tz = datetime.timezone(datetime.timedelta(hours=timezone_offset_hours or 0.0))
    now = datetime.datetime.now(tz)
    return f"Current Date and Time: {now.strftime('%Y-%m-%d %H:%M:%S %Z')} (UTC offset: {timezone_offset_hours} hours)"


@app.tool()
def query_database(sql_query: str) -> str:
    """Executes a SQL query against the local SQLite inventory database and returns formatted results or error message."""
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        cursor.execute(sql_query)
        if sql_query.strip().upper().startswith("SELECT") or sql_query.strip().upper().startswith("PRAGMA"):
            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            conn.close()
            if not rows:
                return "Query executed successfully. Result: No rows returned."
            formatted = f"Columns: {', '.join(columns)}\nRows:\n"
            for row in rows:
                formatted += f" - {row}\n"
            return formatted
        else:
            conn.commit()
            affected = cursor.rowcount
            conn.close()
            return f"Query executed successfully. Affected rows: {affected}"
    except Exception as e:
        return f"Database Error: {str(e)}"


@app.tool()
def calculate(expression: str) -> str:
    """Safely evaluates a basic mathematical expression (e.g. '15 * 4.5 + 100')."""
    allowed_chars = set("0123456789+-*/(). %")
    if not all(c in allowed_chars for c in expression):
        return "Error: Expression contains disallowed characters. Only basic math operators (+, -, *, /, %, parenthesis) are permitted."
    try:
        # Evaluate securely with empty globals/locals
        result = eval(expression, {"__builtins__": {}}, {})
        return f"Result: {result}"
    except Exception as e:
        return f"Evaluation Error: {str(e)}"


if __name__ == "__main__":
    app.run()

