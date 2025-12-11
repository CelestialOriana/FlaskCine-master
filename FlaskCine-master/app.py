from flask import Flask, render_template, redirect, url_for, request
import pymysql
from pymysql.err import MySQLError


from config_db import DB_HOST, DB_NAME, DB_USER, DB_PASSWORD

app = Flask(__name__)


# ---------------- Connexion à la base ---------------- #

def get_connection():

    return pymysql.connect(
        host=DB_HOST,
        user=DB_USER,
        password=DB_PASSWORD,
        database=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )


# ---------------- Routes ---------------- #

@app.route('/')

def index():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        """
        Sélectionne la température, l’humidité et le CO₂
        en reliant les tables mesure, carte et salle,
        pour récupérer la dernière mesure de la salle numéro 1.
        """
        sql = """
              SELECT m.temperature, m.humidite, m.co2
              FROM mesure m
                       JOIN carte c ON m.id_carte = c.id_carte
                       JOIN salle s ON c.id_salle = s.id_salle
              WHERE s.numero = 1
              ORDER BY m.date_time DESC LIMIT 1; \
              """

        cursor.execute(sql)
        row = cursor.fetchone()

        temperature = row["temperature"]
        humidite = row["humidite"]
        co2 = row["co2"]

    except:
        temperature = humidite = co2 = None

    return render_template("index.html",
                           temperature=temperature,
                           humidite=humidite,
                           co2=co2)

@app.route('/donnees')
def donnees():
    return redirect(url_for('donnees_salle', num_salle=1))


@app.route('/donnees/<int:num_salle>')
def donnees_salle(num_salle):
    try:
        conn = get_connection()
        cursor = conn.cursor()
        """
        Sélectionne le nom de la salle & son numéro
        """
        sql_salle = """
        SELECT nom
        FROM salle
        WHERE numero = %s;
        """
        cursor.execute(sql_salle, (num_salle,))
        row_salle = cursor.fetchone()
        if row_salle is None:
            return render_template(
                "erreur.html",
                erreur=f"Salle avec le numéro {num_salle} inconnue."
            )

        """
        30 dernières mesures de cette salle, avec l'horodatage
        """
        sql_mesures = """
        SELECT 
            m.date_time,
            m.temperature,
            m.humidite,
            m.co2
        FROM mesure m
        JOIN carte c ON m.id_carte = c.id_carte
        JOIN salle s ON c.id_salle = s.id_salle
        WHERE s.numero = %s
        ORDER BY m.date_time DESC
        LIMIT 30;
        """
        cursor.execute(sql_mesures, (num_salle,))
        rows = cursor.fetchall()  # liste de dicts

        rows = rows[::-1]

        tableau = []
        for row in rows:
            date_time = row["date_time"].strftime("%d/%m/%y - %Hh%M")
            temperature = row["temperature"]
            humidite = row["humidite"]
            co2 = row["co2"]

            temp_str = f"{float(temperature):.1f}°C"
            hum_str = f"{float(humidite):.0f}%"
            co2_str = f"{float(co2):.0f}ppm"

            tableau.append((date_time, temp_str, hum_str, co2_str))

    except MySQLError as e:
        return render_template("erreur.html", erreur=str(e))

    finally:
        try:
            cursor.close()
            conn.close()
        except Exception:
            pass

    return render_template('donnees.html', num_salle=num_salle, tableau=tableau)


@app.route('/salles')
def salles():
    try:
        conn = get_connection()
        cursor = conn.cursor()
        """
        Sélectionne le numéro et le nom de chaque salle, en le classant par numéro
        """
        sql = """
        SELECT numero, nom
        FROM salle
        ORDER BY numero;
        """
        cursor.execute(sql)
        rows = cursor.fetchall()

        salles = [{"numero": r["numero"], "nom": r["nom"]} for r in rows]

    except MySQLError as e:
        return render_template("erreur.html", erreur=str(e))

    finally:
        try:
            cursor.close()
            conn.close()
        except Exception:
            pass

    return render_template('salles.html', salles=salles)


@app.route('/erreur')
def erreur():
    # Page d’erreur
    return render_template('erreur.html', erreur=f"L'erreur est {{erreur}}")


@app.route('/graphique_salle/<int:num_salle>')
def graphique_salle(num_salle):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Vérifier que la salle existe + récupérer son nom
        sql_salle = """
        SELECT nom
        FROM salle
        WHERE numero = %s;
        """
        cursor.execute(sql_salle, (num_salle,))
        row_salle = cursor.fetchone()
        if row_salle is None:
            return render_template(
                "erreur.html",
                erreur=f"Salle avec le numéro {num_salle} inconnue."
            )
        nom_salle = row_salle["nom"]

        # 30 dernières mesures
        sql_mesures = """
        SELECT 
            m.date_time,
            m.temperature,
            m.humidite,
            m.co2
        FROM mesure m
        JOIN carte c ON m.id_carte = c.id_carte
        JOIN salle s ON c.id_salle = s.id_salle
        WHERE s.numero = %s
        ORDER BY m.date_time DESC
        LIMIT 30;
        """
        cursor.execute(sql_mesures, (num_salle,))
        rows = cursor.fetchall()   # liste de dicts

        rows = rows[::-1]

        mesures = []
        for row in rows:
            date_str = row["date_time"].strftime("%Y-%m-%d %H:%M")
            temperature = float(row["temperature"]) if row["temperature"] is not None else None
            co2 = float(row["co2"]) if row["co2"] is not None else None

            mesures.append({
                "date": date_str,
                "temperature": temperature,
                "co2": co2
            })


    except MySQLError as e:
        return render_template("erreur.html", erreur=str(e))

    finally:
        try:
            cursor.close()
            conn.close()
        except Exception:
            pass

    return render_template(
        'graphique_salle.html',
        num_salle=num_salle,
        nom_salle=nom_salle,
        mesures=mesures
    )

def formatVersion(v):
    if v is None:
        return 0
    v = v.lower()
    if v == "vf":
        return "VF"
    elif v == "vo":
        return "VO"
    return v.upper()

#----------------------/salle----------------------------#
@app.route('/seances/<int:num_salle>')
def seances(num_salle):
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Vérifier que la salle existe + récupérer son id + nom
        sql_salle = """
        SELECT id_salle, nom
        FROM salle
        WHERE numero = %s;
        """
        cursor.execute(sql_salle, (num_salle,))
        row_salle = cursor.fetchone()

        if row_salle is None:
            return render_template(
                "erreur.html",
                erreur=f"Salle avec le numéro {num_salle} inconnue."
            )

        id_salle = row_salle["id_salle"]
        nom_salle = row_salle["nom"]

        # Requête des séances pour cette salle (REQ DU TP)
        sql_seances = """
        SELECT 
            f.titre,
            se.horaire,
            se.version,
            f.interdit_16
        FROM seance se
        JOIN film f ON se.film_id = f.id_film
        WHERE se.salle_id = %s
        ORDER BY se.horaire;
        """
        cursor.execute(sql_seances, (id_salle,))
        rows = cursor.fetchall()   # liste de dicts

        # --- Affichage en console comme demandé dans l'énoncé ---
        print("Séances pour la salle", num_salle)
        for r in rows:
            print(r)

        # Préparation des données pour le template
        seances = []
        for r in rows:
            horaire_str = r["horaire"].strftime("%d/%m/%Y %H:%M")
            seances.append({
                "titre": r["titre"],
                "horaire": horaire_str,
                "version": formatVersion(r["version"]),
                "interdit_16": bool(r["interdit_16"])
            })

    except MySQLError as e:
        return render_template("erreur.html", erreur=str(e))

    finally:
        try:
            cursor.close()
            conn.close()
        except Exception:
            pass

    return render_template(
        "seances.html",
        num_salle=num_salle,
        nom_salle=nom_salle,
        seances=seances
    )

@app.route('/getseances')
def getseances():
    num_salle = request.args.get("numSalle", type=int)
    if num_salle is None:
        return "Erreur : paramètre numSalle manquant", 400

    try:
        conn = get_connection()
        cursor = conn.cursor()

        sql_salle = """
        SELECT id_salle
        FROM salle
        WHERE numero = %s;
        """
        cursor.execute(sql_salle, (num_salle,))
        salle = cursor.fetchone()
        if salle is None:
            return "Salle inconnue", 404

        id_salle = salle["id_salle"]

        sql = """
        SELECT 
            f.titre,
            se.horaire,
            se.version,
            f.interdit_16
        FROM seance se
        JOIN film f ON se.film_id = f.id_film
        WHERE se.salle_id = %s
        ORDER BY se.horaire;
        """
        cursor.execute(sql, (id_salle,))
        rows = cursor.fetchall()

        seances = []
        for r in rows:
            horaire = r["horaire"].strftime("%Hh%M")
            version = "F" if r["version"].lower() == "vf" else "O"
            inter = "16" if r["interdit_16"] else ""
            seances.append({
                "horaire": horaire,
                "titre": r["titre"],
                "version": version,
                "interdiction": inter
            })

    except MySQLError as e:
        return str(e), 500

    finally:
        try:
            cursor.close()
            conn.close()
        except:
            pass

    return render_template("getseances.html", seances=seances)





# ---------------- Lancement de l'appli ---------------- #

if __name__ == "__main__":
    app.run(debug=True)
