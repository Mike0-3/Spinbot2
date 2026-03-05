import discord
from discord.ext import tasks
from discord import app_commands
import sqlite3
import random
from datetime import datetime
import asyncio
import os
from dotenv import load_dotenv

from dotenv import load_dotenv
load_dotenv(dotenv_path="roba.env")

TOKEN = os.getenv("DISCORD_TOKEN")
ROLEPLAYER_ID = 1425156914613977151
STAFFER_ID = 1425156914706387035
GUILD_ID = 1425156914165055501

intents = discord.Intents.default()
intents.members = True

# --- DATABASE ---
conn = sqlite3.connect("database.db")
cursor = conn.cursor()
cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY,
    counter INTEGER DEFAULT 0,
    last_update TEXT
)
""")
conn.commit()

def add_user_if_not_exists(user_id):
    cursor.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
    if cursor.fetchone() is None:
        cursor.execute(
            "INSERT INTO users (user_id, counter, last_update) VALUES (?, ?, ?)",
            (user_id, 0, None)
        )
        conn.commit()

# --- BOT ---
class SpinBot(discord.Client):
    def __init__(self):
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        guild = discord.Object(id=GUILD_ID)
        await self.tree.sync(guild=guild)
        print("Slash commands sincronizzati.")
        monthly_update.start()

bot = SpinBot()
GUILD = discord.Object(id=GUILD_ID)

# --- TASK MENSILE ---
@tasks.loop(hours=24)
async def monthly_update():
    now = datetime.now()
    current_month = now.strftime("%Y-%m")
    cursor.execute("SELECT user_id, last_update FROM users")
    for user_id, last_update in cursor.fetchall():
        if last_update != current_month:
            cursor.execute(
                "UPDATE users SET counter = counter + 1, last_update = ? WHERE user_id = ?",
                (current_month, user_id)
            )
    conn.commit()
    print("Controllo mensile completato.")

# --- EVENTI ---
@bot.event
async def on_ready():
    print(f"Bot online come {bot.user}")
    for cmd in bot.tree.get_commands(guild=GUILD):
        print(f"Comando registrato: {cmd.name}")

@bot.event
async def on_member_update(before, after):
    roleplayer = after.guild.get_role(ROLEPLAYER_ID)
    if roleplayer and roleplayer in after.roles and roleplayer not in before.roles:
        add_user_if_not_exists(after.id)

# --- SLASH COMMANDS ---
@bot.tree.command(name="spin", description="Effettua uno spin da 1 a 100", guild=GUILD)
async def spin(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=False)  # visibile a tutti
    roleplayer = interaction.guild.get_role(ROLEPLAYER_ID)
    if roleplayer is None or roleplayer not in interaction.user.roles:
        await interaction.followup.send("Non hai il ruolo Roleplayer.", ephemeral=False)
        return

    add_user_if_not_exists(interaction.user.id)
    cursor.execute("SELECT counter FROM users WHERE user_id = ?", (interaction.user.id,))
    counter = cursor.fetchone()[0]
    if counter <= 0:
        await interaction.followup.send("Non hai spin disponibili!", ephemeral=False)
        return

    number = random.randint(1, 100)

    # Controllo ricompense speciali
    special = None
    if 40 <= number <= 50:
        special = "Copia poteri"
    elif 10 <= number <= 15:
        special = "Manipolazione dell'anima"
    elif 97 <= number <= 100:
        special = "Restrizione Magica"
    elif 80 <= number <= 90:
        special = "Forgia armi"

    cursor.execute("UPDATE users SET counter = counter - 1 WHERE user_id = ?", (interaction.user.id,))
    conn.commit()

    msg = f"🎲 {interaction.user.mention} ha ottenuto **{number}**!\nSpin rimasti: {counter-1}"
    if special:
        msg += f"\n✨ Ha sbloccato: **{special}**!"
    await interaction.followup.send(msg, ephemeral=False)  # visibile a tutti

@bot.tree.command(name="counter", description="Mostra i tuoi spin disponibili", guild=GUILD)
async def counter(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    add_user_if_not_exists(interaction.user.id)
    cursor.execute("SELECT counter FROM users WHERE user_id = ?", (interaction.user.id,))
    counter = cursor.fetchone()[0]
    await interaction.followup.send(f"Hai **{counter}** spin disponibili.", ephemeral=True)

@bot.tree.command(name="setcounter", description="Modifica il counter di un membro (Solo Staff)", guild=GUILD)
@app_commands.describe(member="Membro", amount="Nuovo valore del counter")
async def setcounter(interaction: discord.Interaction, member: discord.Member, amount: int):
    await interaction.response.defer(ephemeral=True)
    staff_role = interaction.guild.get_role(STAFFER_ID)
    if staff_role is None or staff_role not in interaction.user.roles:
        await interaction.followup.send("Non hai il ruolo Staffer.", ephemeral=True)
        return
    add_user_if_not_exists(member.id)
    cursor.execute("UPDATE users SET counter = ? WHERE user_id = ?", (amount, member.id))
    conn.commit()
    await interaction.followup.send(f"Counter di {member.mention} impostato a {amount}", ephemeral=True)

# --- RUN ---
bot.run(TOKEN)