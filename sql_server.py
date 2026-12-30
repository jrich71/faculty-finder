"""A read-only MCP server over your SQLite database (data/app.db).

The agent reaches your tables only through these four tools: three general ones and find_experts, which is ours.
Read-only is enforced here, in code, not in the agent's prompt:
the database is opened in read-only mode, one statement per call, SELECT or WITH only.

Run it on its own to check it starts:  python sql_server.py
The agent starts it for you over stdio (see agent.py).
"""

import os
import re
import sqlite3

from mcp.server.mcpserver import MCPServer

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "app.db")
MAX_ROWS = 50

mcp = MCPServer("app-db")


def connect():
    if not os.path.exists(DB):
        raise FileNotFoundError("data/app.db not found. Run: python load_tables.py")
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True)


@mcp.tool()
def list_tables() -> str:
    """List every table in the database with its row count. Call this first."""
    with connect() as conn:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
        counts = {n: conn.execute('SELECT COUNT(*) FROM "%s"' % n).fetchone()[0] for n in names}
        return "\n".join(f"{n} ({c} rows)" for n, c in counts.items()) or "No tables."


@mcp.tool()
def describe_table(table: str) -> str:
    """Show a table's columns and types, and three example rows. Call before writing a query on it."""
    with connect() as conn:
        if table not in [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]:
            return f"Error: no table named {table!r}. Call list_tables."
        cols = conn.execute(f'PRAGMA table_info("{table}")').fetchall()
        rows = conn.execute(f'SELECT * FROM "{table}" LIMIT 3').fetchall()
        return "Columns: " + ", ".join(f"{c[1]} {c[2]}" for c in cols) + "\nExamples:\n" + "\n".join(map(str, rows))


@mcp.tool()
def run_query(sql: str) -> str:
    """Run one read-only SQL query (SELECT or WITH) on the database. Returns the columns and up to 50 rows."""
    statement = sql.strip().rstrip(";").strip()
    if ";" in statement:
        return "Error: one statement per call."
    if not re.match(r"(?is)^(select|with)\b", statement):
        return "Error: read-only. Only SELECT or WITH queries are allowed."
    try:
        with connect() as conn:
            cur = conn.execute(statement)
            cols = [d[0] for d in cur.description or []]
            rows = cur.fetchmany(MAX_ROWS + 1)
    except sqlite3.Error as error:
        return f"Error: {error}"
    more = f"\n(only the first {MAX_ROWS} rows shown)" if len(rows) > MAX_ROWS else ""
    return f"SQL: {statement}\nColumns: {cols}\n" + "\n".join(map(str, rows[:MAX_ROWS])) + more


def rows_of(conn, sql, *values):
    return [r[0] for r in conn.execute(sql, values)]


@mcp.tool()
def find_experts(expertise: str, place: str = "") -> str:
    """Find people by expertise, and by country or region if given. Use this to look for people in the database.

    expertise: one topic, such as "tuberculosis". It matches listed interests, and words in the short bio.
    place: one country or region, such as "Kenya". Leave empty for anywhere.
    Each person appears once. IGHS core faculty and global affiliates come first, then other affiliates.
    For totals or comparisons, write your own query with run_query."""
    where = ["(EXISTS (SELECT 1 FROM interests i WHERE i.person_id = p.person_id AND i.interest LIKE :topic) OR p.bio LIKE :topic)"]
    if place.strip():
        where.append("EXISTS (SELECT 1 FROM countries c WHERE c.person_id = p.person_id AND c.place LIKE :place)")
    sql = f"""SELECT p.name, p.role, p.organization,
 (SELECT group_concat(interest, '; ') FROM interests i WHERE i.person_id = p.person_id) AS interests,
 (SELECT group_concat(place, '; ') FROM countries c WHERE c.person_id = p.person_id) AS places, p.bio, p.profile_url
FROM people p WHERE {' AND '.join(where)}
ORDER BY EXISTS (SELECT 1 FROM interests i WHERE i.person_id = p.person_id AND i.interest LIKE :topic) DESC, p.role = 'affiliate', p.name"""
    values = {"topic": f"%{expertise.strip()}%", "place": f"%{place.strip()}%"}
    if len(expertise.strip()) < 2:
        return "Error: give one topic of at least two letters."
    try:
        with connect() as conn:
            rows = conn.execute(sql, values).fetchall()
            if not rows:
                return ("No results found. Interests in the database: " + "; ".join(rows_of(conn, "SELECT DISTINCT interest FROM interests ORDER BY 1"))
                        + ". Places: " + "; ".join(rows_of(conn, "SELECT DISTINCT place FROM countries ORDER BY 1")))
    except sqlite3.Error as error:
        return f"Error: {error}"
    shown = "\n\n".join(f"{n}. {r[0]} | {r[1]} | {r[2]} | interests: {r[3] or 'none listed'} | places: {r[4] or 'none listed'}\n{r[5] or 'no bio'}\n{r[6]}"
                        for n, r in enumerate(rows[:20], 1))
    return f"{len(rows)} people match {expertise!r}{' in ' + place if place.strip() else ''}. Showing {min(20, len(rows))}.\n\n{shown}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
