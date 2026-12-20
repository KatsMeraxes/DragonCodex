import discord
from discord.ext import commands
from discord import app_commands
import random
import sqlite3
import os
import asyncio
import unicodedata

TOKEN = os.getenv("DISCORD_TOKEN")

intents = discord.Intents.default()
intents.message_content = True
intents.guilds = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Dragones disponibles y sus rarezas
DRAGONES = {
    "Común": [
        "Terrible Terror",
        "Gronckle",
        "Gronckle Bebé"
    ],
    "Poco común": [
        "Deadly Nadder",
        "Zippleback",
        "Hideous Zippleback"
    ],
    "Raro": [
        "Monstrous Nightmare",
        "Rumblehorn",
        "Flightmare"
    ],
    "Épico": [
        "Skrill",
        "Death Song",
        "Timberjack"
    ],
    "Legendario": [
        "Night Fury",
        "Light Fury"
    ]
}

PESOS = [50, 25, 15, 8, 2]
RAREZAS = list(DRAGONES.keys())

# Base de datos
db = sqlite3.connect("dragons.db")
cursor = db.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS coleccion (
    usuario TEXT,
    dragon TEXT,
    rareza TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS configuracion (
    servidor TEXT PRIMARY KEY,
    canal TEXT
)
""")

db.commit()

# Capturas activas por canal
apariciones = {}

def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn").strip()

def obtener_canal(guild_id):
    resultado = cursor.execute(
        "SELECT canal FROM configuracion WHERE servidor = ?",
        (str(guild_id),)
    ).fetchone()
    return int(resultado[0]) if resultado else None

def guardar_captura(usuario, dragon, rareza):
    cursor.execute(
        "INSERT INTO coleccion VALUES (?, ?, ?)",
        (str(usuario), dragon, rareza)
    )
    db.commit()

@bot.event
async def on_ready():
    await bot.tree.sync()
    print(f"DragonCodex conectado como {bot.user}")

@bot.tree.command(name="canal", description="Configura el canal de aparición de dragones")
@app_commands.checks.has_permissions(manage_guild=True)
async def canal(interaction: discord.Interaction, canal: discord.TextChannel):
    cursor.execute(
        "INSERT OR REPLACE INTO configuracion VALUES (?, ?)",
        (str(interaction.guild_id), str(canal.id))
    )
    db.commit()
    await interaction.response.send_message(
        f"¡Listo! Los dragones aparecerán en {canal.mention}.",
        ephemeral=True
    )

@bot.tree.command(name="coleccion", description="Muestra tus dragones capturados")
async def coleccion(interaction: discord.Interaction):
    resultados = cursor.execute(
        "SELECT dragon, rareza FROM coleccion WHERE usuario = ?",
        (str(interaction.user.id),)
    ).fetchall()

    if not resultados:
        await interaction.response.send_message(
            "Todavía no capturaste ningún dragón. ¡Salí a explorar!",
            ephemeral=True
        )
        return

    texto = "\n".join(
        f"🐉 {dragon} — {rareza}" for dragon, rareza in resultados
    )

    await interaction.response.send_message(
        f"**Colección de {interaction.user.display_name}**\n{texto}",
        ephemeral=True
    )

@bot.tree.command(name="dragondex", description="Consulta los dragones disponibles")
async def dragondex(interaction: discord.Interaction):
    texto = ""
    for rareza, dragones in DRAGONES.items():
        texto += f"\n**{rareza}**\n"
        texto += "\n".join(f"• {d}" for d in dragones)
        texto += "\n"

    await interaction.response.send_message(texto, ephemeral=True)

@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    canal_configurado = obtener_canal(message.guild.id)

    if message.channel.id != canal_configurado:
        return

    canal_id = message.channel.id

    # Comprobar si hay un dragón esperando ser capturado
    if canal_id in apariciones:
        dragon, rareza = apariciones[canal_id]

        if normalizar(message.content) == normalizar(dragon):
            guardar_captura(message.author.id, dragon, rareza)
            del apariciones[canal_id]

            await message.channel.send(
                f"🎉 ¡{message.author.mention} capturó un **{dragon}**!\n"
                f"Rareza: **{rareza}**"
            )
        return

    # Probabilidad de aparición: 1 entre 30 mensajes
    if random.randint(1, 30) == 1:
        rareza = random.choices(RAREZAS, weights=PESOS, k=1)[0]
        dragon = random.choice(DRAGONES[rareza])

        apariciones[canal_id] = (dragon, rareza)

        await message.channel.send(
            "🐉 **¡Un dragón salvaje ha aparecido!**\n"
            "¡Escribí su nombre para intentar capturarlo!"
        )

        async def expirar():
            await asyncio.sleep(60)
            if apariciones.get(canal_id) == (dragon, rareza):
                del apariciones[canal_id]
                await message.channel.send(
                    f"💨 ¡El **{dragon}** escapó!"
                )

        asyncio.create_task(expirar())

    await bot.process_commands(message)

if not TOKEN:
    raise RuntimeError("Falta configurar la variable DISCORD_TOKEN.")

bot.run(TOKEN)
