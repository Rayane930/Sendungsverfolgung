import sqlite3
from datetime import date, timedelta

from flask import Flask, flash, g, redirect, render_template, request, url_for

DB_NAME = "sendungen.db"
STATI = ["Bestellt", "Unterwegs", "Im Hafen", "Geliefert"]
REEDEREIEN = ["MSC", "Maersk", "CMA CGM", "Hapag-Lloyd", "Andere"]

app = Flask(__name__)
app.secret_key = "bitte-aendern"


def verbinden():
    verbindung = sqlite3.connect(DB_NAME)
    verbindung.row_factory = sqlite3.Row
    verbindung.execute("PRAGMA foreign_keys = ON")
    verbindung.execute(
        """CREATE TABLE IF NOT EXISTS lieferanten (
               id   INTEGER PRIMARY KEY AUTOINCREMENT,
               name TEXT NOT NULL UNIQUE,
               land TEXT NOT NULL
           )"""
    )
    verbindung.execute(
        """CREATE TABLE IF NOT EXISTS sendungen (
               id          INTEGER PRIMARY KEY AUTOINCREMENT,
               referenz    TEXT NOT NULL UNIQUE,
               lieferant_id INTEGER NOT NULL REFERENCES lieferanten(id),
               reederei    TEXT NOT NULL,
               hafen       TEXT NOT NULL,
               abfahrt     TEXT,
               erwartet    TEXT NOT NULL,
               angekommen  TEXT,
               status      TEXT NOT NULL DEFAULT 'Bestellt'
           )"""
    )
    verbindung.commit()
    return verbindung


def get_db():
    if "db" not in g:
        g.db = verbinden()
    return g.db


@app.teardown_appcontext
def close_db(_fehler):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def datum_pruefen(text):
    try:
        return date.fromisoformat(text).isoformat()
    except (ValueError, TypeError):
        return None


@app.route("/")
def dashboard():
    db = get_db()
    heute = date.today()
    heute_text = heute.isoformat()
    bis_text = (heute + timedelta(days=14)).isoformat()

    zaehler = {z["status"]: z["anzahl"] for z in db.execute(
        "SELECT status, COUNT(*) AS anzahl FROM sendungen GROUP BY status"
    )}
    anzahl = {status: zaehler.get(status, 0) for status in STATI}

    verspaetet = db.execute(
        """SELECT s.id, s.referenz, l.name AS lieferant, s.erwartet,
                  CAST(julianday(?) - julianday(s.erwartet) AS INTEGER) AS tage
           FROM sendungen s JOIN lieferanten l ON l.id = s.lieferant_id
           WHERE s.status != 'Geliefert' AND s.erwartet < ?
           ORDER BY s.erwartet""",
        (heute_text, heute_text),
    ).fetchall()

    bald = db.execute(
        """SELECT s.id, s.referenz, l.name AS lieferant, s.hafen, s.erwartet
           FROM sendungen s JOIN lieferanten l ON l.id = s.lieferant_id
           WHERE s.status != 'Geliefert' AND s.erwartet BETWEEN ? AND ?
           ORDER BY s.erwartet""",
        (heute_text, bis_text),
    ).fetchall()

    schnitt = db.execute(
        """SELECT AVG(MAX(0, julianday(angekommen) - julianday(erwartet)))
           FROM sendungen WHERE status = 'Geliefert' AND angekommen IS NOT NULL"""
    ).fetchone()[0]

    return render_template(
        "dashboard.html",
        anzahl=anzahl,
        verspaetet=verspaetet,
        bald=bald,
        schnitt=schnitt,
    )


@app.route("/lieferanten", methods=["GET", "POST"])
def lieferanten():
    db = get_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        land = request.form.get("land", "").strip()
        if not name or not land:
            flash("Name und Land dürfen nicht leer sein.", "fehler")
        else:
            try:
                db.execute(
                    "INSERT INTO lieferanten (name, land) VALUES (?, ?)", (name, land)
                )
                db.commit()
                flash(f"Lieferant '{name}' wurde angelegt.", "ok")
            except sqlite3.IntegrityError:
                flash("Diesen Lieferanten gibt es schon.", "fehler")
        return redirect(url_for("lieferanten"))

    liste = db.execute(
        """SELECT l.id, l.name, l.land, COUNT(s.id) AS anzahl
           FROM lieferanten l LEFT JOIN sendungen s ON s.lieferant_id = l.id
           GROUP BY l.id ORDER BY l.name"""
    ).fetchall()
    return render_template("lieferanten.html", lieferanten=liste)


@app.route("/sendungen", methods=["GET", "POST"])
def sendungen():
    db = get_db()
    if request.method == "POST":
        referenz = request.form.get("referenz", "").strip()
        lieferant_id = request.form.get("lieferant_id", type=int)
        reederei = request.form.get("reederei", "")
        hafen = request.form.get("hafen", "").strip()
        abfahrt = request.form.get("abfahrt", "").strip()
        erwartet = datum_pruefen(request.form.get("erwartet", ""))
        abfahrt_text = datum_pruefen(abfahrt) if abfahrt else None

        if not referenz or not hafen or lieferant_id is None or reederei not in REEDEREIEN:
            flash("Bitte alle Pflichtfelder ausfüllen.", "fehler")
        elif erwartet is None:
            flash("Bitte ein gültiges Ankunftsdatum eingeben.", "fehler")
        elif abfahrt and abfahrt_text is None:
            flash("Das Abfahrtsdatum ist ungültig.", "fehler")
        elif abfahrt_text and abfahrt_text > erwartet:
            flash("Die Ankunft kann nicht vor der Abfahrt liegen.", "fehler")
        else:
            try:
                db.execute(
                    """INSERT INTO sendungen
                       (referenz, lieferant_id, reederei, hafen, abfahrt, erwartet)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    (referenz, lieferant_id, reederei, hafen, abfahrt_text, erwartet),
                )
                db.commit()
                flash(f"Sendung '{referenz}' wurde angelegt.", "ok")
            except sqlite3.IntegrityError:
                db.rollback()
                flash("Diese Referenz gibt es schon oder der Lieferant fehlt.", "fehler")
        return redirect(url_for("sendungen"))

    q = request.args.get("q", "").strip()
    status = request.args.get("status", "")
    heute = date.today().isoformat()

    sql = """SELECT s.id, s.referenz, l.name AS lieferant, s.reederei, s.hafen,
                    s.erwartet, s.status,
                    CASE WHEN s.status != 'Geliefert' AND s.erwartet < ?
                         THEN CAST(julianday(?) - julianday(s.erwartet) AS INTEGER)
                         ELSE 0 END AS verspaetung
             FROM sendungen s JOIN lieferanten l ON l.id = s.lieferant_id
             WHERE 1 = 1"""
    parameter = [heute, heute]
    if q:
        sql += " AND (s.referenz LIKE ? OR l.name LIKE ?)"
        parameter += [f"%{q}%", f"%{q}%"]
    if status in STATI:
        sql += " AND s.status = ?"
        parameter.append(status)
    sql += " ORDER BY s.erwartet"

    liste = db.execute(sql, parameter).fetchall()
    lieferanten_liste = db.execute("SELECT id, name FROM lieferanten ORDER BY name").fetchall()
    return render_template(
        "sendungen.html",
        sendungen=liste,
        lieferanten=lieferanten_liste,
        stati=STATI,
        reedereien=REEDEREIEN,
        q=q,
        status=status,
    )


@app.route("/sendungen/<int:sendung_id>")
def sendung_zeigen(sendung_id):
    sendung = get_db().execute(
        """SELECT s.*, l.name AS lieferant, l.land
           FROM sendungen s JOIN lieferanten l ON l.id = s.lieferant_id
           WHERE s.id = ?""",
        (sendung_id,),
    ).fetchone()
    if sendung is None:
        return "Diese Sendung gibt es nicht.", 404

    erwartet = date.fromisoformat(sendung["erwartet"])
    if sendung["status"] == "Geliefert" and sendung["angekommen"]:
        tage = (date.fromisoformat(sendung["angekommen"]) - erwartet).days
        info = f"{tage} Tage zu spät geliefert" if tage > 0 else "Pünktlich geliefert"
    elif erwartet < date.today():
        info = f"{(date.today() - erwartet).days} Tage überfällig"
    else:
        info = f"Noch {(erwartet - date.today()).days} Tage bis zur erwarteten Ankunft"
    return render_template("sendung.html", sendung=sendung, info=info, stati=STATI)


@app.route("/sendungen/<int:sendung_id>/status", methods=["POST"])
def status_aendern(sendung_id):
    db = get_db()
    neu = request.form.get("status", "")
    if neu not in STATI:
        flash("Ungültiger Status.", "fehler")
        return redirect(url_for("sendung_zeigen", sendung_id=sendung_id))
    angekommen = date.today().isoformat() if neu == "Geliefert" else None
    cursor = db.execute(
        "UPDATE sendungen SET status = ?, angekommen = ? WHERE id = ?",
        (neu, angekommen, sendung_id),
    )
    db.commit()
    if cursor.rowcount == 0:
        return "Diese Sendung gibt es nicht.", 404
    flash(f"Status wurde auf '{neu}' gesetzt.", "ok")
    return redirect(url_for("sendung_zeigen", sendung_id=sendung_id))


@app.route("/sendungen/<int:sendung_id>/loeschen", methods=["POST"])
def sendung_loeschen(sendung_id):
    db = get_db()
    db.execute("DELETE FROM sendungen WHERE id = ?", (sendung_id,))
    db.commit()
    flash("Sendung wurde gelöscht.", "ok")
    return redirect(url_for("sendungen"))


if __name__ == "__main__":
    app.run(debug=True)
