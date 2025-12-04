import os
import secrets
import string

from flask import Flask, request
import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise ValueError("DATABASE_URL manquant dans le .env")

# === Tes rôles Discord ===
AVAILABLE_ROLES = {
    "Élève Scalping":  1227744212678742026,
    "Élève Swing":     1325732746378612756,
    "Élève Master":    1325732817010819144,
    "Élève Crypto":    1344619387923206186,
    "Élève IA":        1421100871395311629,
    "Verified":        1421100871395311629,
}

app = Flask(__name__)


def get_db_connection():
    conn = psycopg2.connect(DATABASE_URL)
    return conn


def generate_otp(length=8):
    alphabet = string.ascii_uppercase + string.digits
    return "".join(secrets.choice(alphabet) for _ in range(length))


@app.route("/", methods=["GET", "POST"])
def index():
    generated_code = None

    conn = get_db_connection()
    c = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    # --- Gestion du formulaire ---
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        selected_roles = request.form.getlist("roles")  # liste d'IDs en string

        if not first_name or not selected_roles:
            conn.close()
            return "Prénom et au moins un rôle sont obligatoires.", 400

        code = generate_otp()
        role_ids_str = ",".join(selected_roles)

        c.execute(
            """
            INSERT INTO otp_codes (code, first_name, role_ids, used)
            VALUES (%s, %s, %s, FALSE)
            """,
            (code, first_name, role_ids_str),
        )
        conn.commit()

        generated_code = code

    # --- Récupération des 5 derniers OTP ---
    c.execute(
        """
        SELECT code, first_name, role_ids, created_at
        FROM otp_codes
        ORDER BY created_at DESC
        LIMIT 5
        """
    )
    rows = c.fetchall()
    conn.close()

    history = []
    for row in rows:
        raw_role_ids = [int(rid) for rid in row["role_ids"].split(",") if rid.strip()]
        # On retrouve les noms de rôles à partir des IDs
        role_names = [
            name for name, rid in AVAILABLE_ROLES.items()
            if rid in raw_role_ids
        ]
        history.append({
            "first_name": row["first_name"],
            "roles": ", ".join(role_names) if role_names else "—",
            "code": row["code"],
        })

    # --- HTML avec Tailwind ---
    html = """
    <!DOCTYPE html>
    <html lang="fr">
    <head>
        <meta charset="utf-8" />
        <title>Générateur OTP Discord</title>
        <script src="https://cdn.tailwindcss.com"></script>
    </head>
    <body class="bg-slate-900 text-slate-100 min-h-screen flex items-center justify-center">
        <div class="w-full max-w-3xl mx-auto p-6">
            <div class="bg-slate-800/80 border border-slate-700 rounded-2xl shadow-lg p-6">
                <h1 class="text-2xl font-bold mb-4 text-sky-400">
                    Générateur d'OTP Discord
                </h1>
                <p class="text-sm text-slate-300 mb-6">
                    Renseigne le prénom et sélectionne les rôles à attribuer pour générer un OTP.
                </p>

                <form method="post" class="space-y-4 mb-6">
                    <div>
                        <label class="block text-sm font-medium mb-1">Prénom</label>
                        <input
                            type="text"
                            name="first_name"
                            required
                            class="w-full rounded-lg border border-slate-600 bg-slate-900/60 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
                            placeholder="Ex : Jean Marie"
                        />
                    </div>

                    <div>
                        <span class="block text-sm font-medium mb-1">Rôles</span>
                        <div class="grid grid-cols-1 md:grid-cols-2 gap-2">
    """

    # Cases à cocher générées automatiquement à partir de AVAILABLE_ROLES
    for role_name, role_id in AVAILABLE_ROLES.items():
        html += f"""
                            <label class="flex items-center gap-2 text-sm bg-slate-900/60 border border-slate-700 rounded-lg px-3 py-2 cursor-pointer hover:border-sky-500 transition">
                                <input
                                    type="checkbox"
                                    name="roles"
                                    value="{role_id}"
                                    class="rounded border-slate-600 bg-slate-800"
                                />
                                <span>{role_name}</span>
                            </label>
        """

    html += """
                        </div>
                    </div>

                    <button
                        type="submit"
                        class="inline-flex items-center justify-center rounded-lg bg-sky-500 hover:bg-sky-400 px-4 py-2 text-sm font-semibold text-slate-900 transition"
                    >
                        Générer l'OTP
                    </button>
                </form>
    """

    # Affichage du code généré
    if generated_code:
        html += f"""
                <div class="mb-6">
                    <h2 class="text-lg font-semibold mb-2 text-emerald-400">OTP généré :</h2>
                    <div class="inline-flex items-center rounded-lg bg-slate-900/80 border border-emerald-500 px-4 py-2 text-lg font-mono tracking-widest">
                        {generated_code}
                    </div>
                </div>
        """

    # Historique des 5 derniers OTP
    html += """
                <div>
                    <h2 class="text-lg font-semibold mb-3 text-slate-200">
                        Historique des 5 derniers OTP
                    </h2>
                    <div class="overflow-hidden rounded-xl border border-slate-700 bg-slate-900/60">
                        <table class="min-w-full text-sm">
                            <thead class="bg-slate-800/80 text-slate-300">
                                <tr>
                                    <th class="px-3 py-2 text-left font-medium">Prénom</th>
                                    <th class="px-3 py-2 text-left font-medium">Rôles</th>
                                    <th class="px-3 py-2 text-left font-medium">OTP</th>
                                </tr>
                            </thead>
                            <tbody class="divide-y divide-slate-800">
    """

    if history:
        for item in history:
            html += f"""
                                <tr>
                                    <td class="px-3 py-2 align-top">{item["first_name"]}</td>
                                    <td class="px-3 py-2 align-top">{item["roles"]}</td>
                                    <td class="px-3 py-2 align-top font-mono tracking-widest">{item["code"]}</td>
                                </tr>
            """
    else:
        html += """
                                <tr>
                                    <td class="px-3 py-3 text-center text-slate-400" colspan="3">
                                        Aucun OTP généré pour le moment.
                                    </td>
                                </tr>
        """

    html += """
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>
    </body>
    </html>
    """

    return html


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0")
