import os
from typing import Optional, List, Any
import yaml
import psycopg2

class DatabaseManager:

            # __init__ ist Konstruktor der Klasse
            # wird automatische beim erstellen einer neuen Klasse aufgerufen
            # Parameter aus Konstruktor werden später genutzt, um eine Verbindung über psycopg2 herzustellen und Abfragen auszuführen

    def __init__(
        self,
        dbname: str = "librarydb",              # name der datenbank
        user: str = "libraryuser",              # username für db - default: "libraryuser"
        password: str = "test_password",        # db-password - default: "mypassword"
        host: str = "localhost",                # adresse des datenbankservers - defautl: "localhost"
        port: int = 5432,                       # port des postgresql - default: "5432"
    ):

            # psycopg2 öffnet eine DB Verbindung zu einer postgresql-DB
            # Fucktion aus PostgreSQL-Python-Treiber

        self.conn = psycopg2.connect(
            dbname=dbname,                      # name der db
            user=user,                          # username für die anmeldung
            password=password,                  # user password
            host=host,                          # adresse datenbankservers (z.b. "localhost" oder IP)
            port=port                           # portnummer des datenbankservers ("5432")
        )

            # erzeugt ein cursor objekt -> notwendig, um SQL Befehle auszuführen
        self.cur = self.conn.cursor()

    def setup_tables(self) -> None:

            # sql zum anlegen der tabellen
            # IF NOT EXIST -> Fehlervermeidung, falls Tabelle schon existiert
            # books enthält informationen zu den büchern
            # user enthält informationen zu benutzern und evtl ausgeliehener bücher

        create_sql = """
        CREATE TABLE IF NOT EXISTS books (                  
            id SERIAL PRIMARY KEY,
            title TEXT NOT NULL,
            author TEXT,
            isbn TEXT UNIQUE,
            available BOOLEAN DEFAULT TRUE
        );
    
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            name TEXT UNIQUE,
            user_type TEXT,
            borrowed_books TEXT[] DEFAULT '{}'
        );
        """

        self.cur.execute(create_sql)            # führt die sql mit dem cursor aus
        self.conn.commit()                      # speichert änderungen dauerhaft in datenbank

    def insert_books_from_yaml(self, filename: str = "books.yml") -> None:

            # yaml einlesen
        with open("books.yml", "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}      # falls datei leer -> leeres py-Dict

        books = data.get("books", [])

            # Iteration über alle Bücher in DB
        for book in books:
            title = book.get("title")     
            author = book.get("author") 
            # ISBN als string speichern        
            isbn = str(book.get("isbn")) if book.get("isbn") is not None else None
            # deafult: buch ist verfügbar
            available = bool(book.get("available", True))

            self.cur.execute(
                """
                INSERT INTO books (title, author, isbn, available)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (isbn) DO UPDATE        
                    SET title = EXCLUDED.title,
                        author = EXCLUDED.author,
                        available = EXCLUDED.available;
                """,
                (title, author, isbn, available)
            )

            # wenn isbn schon existiert, kein fehler -> stattdessen update des existierenden datensatzes
            # isbn bereits als unique definiert -> gibt normal fehler aus, mit ON CONFLICT wird dieser abgefangen

        self.conn.commit()
        print(f"{len(books)} Bücher verarbeitet und in Datenbank geschrieben/aktualisiert.")

    def insert_users_from_yaml(self, filename: str = "books.yml") -> None:

        with open("books.yml", "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        users = data.get("users", [])
        for u in users:
            name = u.get("name")
            user_type = u.get("user_type") or u.get("type") or "standard"
            borrowed_books = u.get("borrowed_books", [])

            if borrowed_books is None:
                borrowed_books = []

            self.cur.execute(
                """
                INSERT INTO users (name, user_type, borrowed_books)
                VALUES (%s, %s, %s)
                ON CONFLICT (name) DO UPDATE
                    SET user_type = EXCLUDED.user_type,
                        borrowed_books = EXCLUDED.borrowed_books;
                """,
                (name, user_type, borrowed_books)
            )

        self.conn.commit()
        print(f"{len(users)} Nutzer verarbeitet und in Datenbank geschrieben/aktualisiert.")

    def list_books(self) -> List[Any]:

            # SQL Abfrage: Abfrage aller Bücher mit den Spalten id, title, author, isbn, available
        self.cur.execute(
            "SELECT id, title, author, isbn, available FROM books ORDER BY id;"
        )

            # holt alle Zeilen aus dem Ergebnis
        rows = self.cur.fetchall()

            # geht jede Zeile durch und formatiert die Inhalte
        for row in rows:
            print(f" - [{row[0]}] {row[1]} von {row[2]} (ISBN {row[3]}) - {'verfügbar' if row[4] else 'ausgeliehen'}")

            # Rückgabe der Zeilen -> Liszte von Tupeln
        return rows

    def list_users(self) -> List[Any]:

        self.cur.execute(
            "SELECT id, name, user_type, borrowed_books FROM users ORDER BY id;"
            )
        rows = self.cur.fetchall()
        for row in rows:
            # borrowed_books ist ein Python-Tupel/List, je nach Adapter; direkt drucken ist ok
            print(f"- [{row[0]}] {row[1]} ({row[2]}) - ausgeliehene Bücher: {row[3]}")
        return rows

    def count_and_warn(self, threshold: int = 2) -> None:

        self.cur.execute("SELECT COUNT(*) FROM books;")
        book_count = self.cur.fetchone()[0]

        self.cur.execute("SELECT COUNT(*) FROM users;")
        user_count = self.cur.fetchone()[0]

        if book_count > threshold:
            print(f" Es sind {book_count} Bücher in der DB (mehr als {threshold}).")
        else:
            print(f"ℹ Es sind {book_count} Bücher in der DB (≤ {threshold}).")

        if user_count > threshold:
            print(f" Es sind {user_count} Nutzer in der DB (mehr als {threshold}).")
        else:
            print(f"ℹ Es sind {user_count} Nutzer in der DB (≤ {threshold}).")

    def close(self) -> None:

        try:
            self.cur.close()
            self.conn.close()
        except Exception:
            pass

if __name__ == "__main__":
    # Beispiel: DB-Verbindungsdaten aus Umgebungsvariablen lesen (sicherer als hardcoden)
    dbname = os.getenv("LIB_DB", "librarydb")
    dbuser = os.getenv("LIB_DB_USER", "libraryuser")
    dbpass = os.getenv("LIB_DB_PASS", "mypassword")
    dbhost = os.getenv("LIB_DB_HOST", "localhost")
    dbport = int(os.getenv("LIB_DB_PORT", 5432))

    db = DatabaseManager(dbname=dbname, user=dbuser, password=dbpass, host=dbhost, port=dbport)
    db.setup_tables()
    db.insert_books_from_yaml("books.yml")
    db.insert_users_from_yaml("books.yml")
    db.count_and_warn(threshold=2)
    print("\n Bücher in DB:")
    db.list_books()
    print("\n Nutzer in DB:")
    db.list_users()
    db.close()
