import os
from datetime import datetime

import discord
from discord.ext import commands
from dotenv import load_dotenv

import psycopg2
import psycopg2.extras

# Charger les variables du fichier .env
load_dotenv()

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
DATABASE_URL = os.getenv("DATABASE_URL")

# Vérifications
if not DISCORD_TOKEN:
    raise ValueError("❌ Le token Discord n'a pas été trouvé dans le fichier .env !")

if not DATABASE_URL:
    raise ValueError("❌ La variable DATABASE_URL n'a pas été trouvée dans le fichier .env !")


def get_db_connection():
    # Connexion à PostgreSQL
    return psycopg2.connect(DATABASE_URL)


intents = discord.Intents.default()
intents.message_content = True
intents.members = True  # nécessaire pour gérer les rôles & pseudos

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Connecté en tant que {bot.user} (ID: {bot.user.id})")


@bot.command(name="otp")
async def otp_command(ctx, code: str = None):
    if code is None:
        await ctx.send("Utilisation : `!otp TON_CODE_OTP`")
        return

    user = ctx.author
    guild = ctx.guild

    if guild is None:
        await ctx.send("Cette commande doit être utilisée sur un serveur, pas en MP.")
        return

    conn = get_db_connection()
    # RealDictCursor -> row["colonne"] au lieu de row[0]
    c = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    try:
        # PostgreSQL utilise %s comme placeholder, pas ?
        c.execute("SELECT * FROM otp_codes WHERE code = %s", (code.upper(),))
        row = c.fetchone()

        if row is None:
            await ctx.send("❌ Code OTP invalide.")
            return

        # used est un BOOLEAN en PostgreSQL
        if row["used"]:
            await ctx.send("⚠️ Ce code OTP a déjà été utilisé.")
            return

        first_name = row["first_name"]
        role_ids_str = row["role_ids"]
        role_ids = [int(rid) for rid in role_ids_str.split(",") if rid.strip()]

        roles_to_add = []
        for rid in role_ids:
            role = guild.get_role(rid)
            if role is None:
                print(f"[WARN] Rôle introuvable pour l'ID {rid} sur le serveur {guild.id}")
            else:
                roles_to_add.append(role)

        # Donner les rôles
        try:
            if roles_to_add:
                await user.add_roles(*roles_to_add, reason="OTP valide")
        except discord.Forbidden:
            await ctx.send("❌ Je n'ai pas les permissions pour ajouter ces rôles.")
            return
        except discord.HTTPException:
            await ctx.send("❌ Erreur lors de l'ajout des rôles.")
            return

        # Changer le pseudo
        try:
            await user.edit(nick=first_name, reason="OTP valide - mise à jour du prénom")
        except discord.Forbidden:
            await ctx.send("⚠️ Rôles attribués, mais je ne peux pas changer ton pseudo (permissions manquantes).")
        except discord.HTTPException:
            await ctx.send("⚠️ Rôles attribués, mais erreur lors du changement de pseudo.")

        # Marquer le code comme utilisé
        c.execute(
            "UPDATE otp_codes SET used = TRUE, used_at = %s WHERE id = %s",
            (datetime.utcnow(), row["id"]),
        )
        conn.commit()

        await ctx.send(f"✅ Code OTP valide ! Rôles attribués et prénom mis à jour en **{first_name}**.")

    finally:
        c.close()
        conn.close()


if __name__ == "__main__":
    bot.run(DISCORD_TOKEN)
