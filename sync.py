import yaml
import psycopg2

class LibrarySync:

    def __init__(self, yaml_file="library.yml", **db_config):
        self.yaml_file = yaml_file                  # speichert den namen der yaml
        self.conn = psycopg2.connect(**db_config)   # die **config übergibt alle key-values an psycopg2.connect
        self.cur = self.conn.cursor()               # erstellt einen cursor für die ausführung von sql befehlen

    def load_yaml(self):
        with open(self.yaml_file, "r", encoding="utf-8") as f:          # 'r' -> Lesemodus
            return yaml.safe_load(f)

    def safe_yaml(self, data):
        with open(self.yaml_file, "w", encoding="utf-8") as f:          # 'w' -> Schreibmodus
            yaml.dump(data, f, allow_unicode=True)                      # allow_unicode -> auch nicht-ascii Zeichen werden erkannt

    def sync_books_from_yaml(self):
        data = self.load_yaml()           # lädt die yaml-Daten 
        books = data.get("books", [])

        for book in books:                # ausführen der sql-befehle
            self.cur.execute(
                """
                INSERT INTO books (title, author, isbn, available)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (isbn) DO UPDATE        
                    SET title = EXCLUDED.title,
                        author = EXCLUDED.author,
                        available = EXCLUDED.available;
                """,
                (book["title"], book["author"], book["isbn"], book["available"]),
            )
        self.conn.commit()                # mit ON CONFLICT werden dubletten abgefangen
  
    def export_books_to_yaml(self):
        self.cur.execute("SELECT title, author, isbn, available FROM books;")
        rows = self.cur.fetchall()

            
        data = {"books": []}                  # erstellt ein PyDict mit einem leeren "books"-Array
        for row in rows:                      # durchläuft jede Zeile der Datenbankergebnisse
            data["books"].append(
                {"title": row[0], "author": row[1], "isbn": row[2], "available": row[3]}
            )

        self.save_yaml(data)                  # speichert das neue dict in der yaml

    def add_book_as_admin(self, username: str, title: str, author: str, isbn: str, available: bool = True):
        yaml_data = self.load_yaml()

        user = next((u for u in yaml_data.get("users", []) if u["username"] == username), None)       # 'next' und ein Generatorausdruck finden das erste passende Element oder None
        if not user or user["role"] != "admin":
            raise PermissionError("Nur Admins dürfen Bücher hinzufügen!")                             # erzeugt einen Fehler, wenn der User keine berechtigung hat

        yaml_data["books"].append(
            {"title": title, "author": author, "isbn": isbn, "available": available}
        )
        self.save_yaml(yaml_data)                                           # speichert die änderungen in der yaml
        self.sync_books_from_yaml()                                         # synchronisiert dann mit der datenbank

    def remove_book_as_admin(self, username: str, isbn: str):
        yaml_data = self.load_yaml()

        user = next((u for u in yaml_data.get("users", []) if u["username"] == username), None)     # gleiche abfrage wie in add_book...-Methode
        if not user or user["role"] != "admin":
            raise PermissonError("Nur Admins dürfen Bücher entfernen!")                             # erzeugt einen Fehler, wenn der User keine berechtigung hat
       
        yaml_data["books"] = [book for book in yaml_data["books"] if book["isbn"] != isbn]
        self.save_yaml(yaml_data)

        self.cur.execute("DELETE FROM books WHERE isbn = %s;", (isbn,))      # löscht das buch aus der db-tabelle
        self.conn.commit()                                                   # bestätigt und speichert die Löschung
        