import discord
from discord import app_commands, ui
from discord.ext import commands, tasks
import datetime, json, os

intents = discord.Intents.default()
intents.members = True
intents.message_content = True
intents.moderation = True

bot = commands.Bot(command_prefix="!", intents=intents)
tree = bot.tree

# ====== NOMI ESATTI DEL TUO SERVER S.I.D. ======
NOME_CANALE_BENVENUTI = "benvenuti"
NOME_CANALE_SEGNALAZIONI = "info-segnalazioni"
NOME_CANALE_TICKET = "ticket"
NOME_CANALE_RECENSIONI = "recensioni"
NOME_CANALE_MAGAZZINO = "magazzino-ticket"

NOME_RUOLO_MEMBRO = "MEMBRO"
NOME_RUOLO_STAFF_SEGNALAZIONE = "STAFF SEGNALAZIONE"
NOME_RUOLO_ASSISTENZA = "ASSISTENZA"
# ====================================

FILE_SEGNALAZIONI = "segnalazioni.json"
FILE_TICKET = "ticket_magazzino.json"

def carica_segnalazioni():
    if os.path.exists(FILE_SEGNALAZIONI):
        with open(FILE_SEGNALAZIONI, "r") as f: return json.load(f)
    return []

def salva_segnalazioni(data):
    with open(FILE_SEGNALAZIONI, "w") as f: json.dump(data, f, indent=4)

def is_staff(interaction, nome_ruolo):
    return any(role.name == nome_ruolo for role in interaction.user.roles)

def get_canale(guild, nome):
    return discord.utils.get(guild.channels, name=nome)

def get_ruolo(guild, nome):
    return discord.utils.get(guild.roles, name=nome)

# ===== PULSANTE TICKET =====
class TicketButton(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="🎟️ Apri Ticket", style=discord.ButtonStyle.blurple, custom_id="open_ticket")
    async def open_ticket(self, interaction: discord.Interaction, button: ui.Button):
        guild = interaction.guild
        categoria = discord.utils.get(guild.categories, name="TICKET")
        if categoria is None: categoria = await guild.create_category("TICKET")

        ruolo_assistenza = get_ruolo(guild, NOME_RUOLO_ASSISTENZA)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True),
            ruolo_assistenza: discord.PermissionOverwrite(view_channel=True, send_messages=True)
        }
        canale = await guild.create_text_channel(f"ticket-{interaction.user.name}", category=categoria, overwrites=overwrites)
        await canale.send(f"{interaction.user.mention} {ruolo_assistenza.mention}\nBenvenuto nel ticket. Descrivi il problema.", view=CloseTicketButton())
        await interaction.response.send_message(f"✅ Ticket creato: {canale.mention}", ephemeral=True)

class CloseTicketButton(ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @ui.button(label="🔒 Chiudi e Salva", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: ui.Button):
        await interaction.response.send_message("📁 Sto salvando la cronologia nel magazzino...")
        canale_magazzino = get_canale(interaction.guild, NOME_CANALE_MAGAZZINO)
        await canale_magazzino.send(f"📁 Ticket chiuso: {interaction.channel.name} da {interaction.user.mention}")
        await interaction.channel.delete()

# ===== EVENTI =====
@bot.event
async def on_ready():
    print(f"🛡️ S.I.D. online come {bot.user}")
    bot.add_view(TicketButton())
    bot.add_view(CloseTicketButton())
    pulisci_segnalazioni.start()
    await tree.sync()

@bot.event
async def on_member_join(member):
    canale = get_canale(member.guild, NOME_CANALE_BENVENUTI)
    ruolo = get_ruolo(member.guild, NOME_RUOLO_MEMBRO)
    await member.add_roles(ruolo)
    embed = discord.Embed(title=f"👋 Benvenuto {member.name}!", description=f"Benvenuto in S.I.D. Sicurezza Italiana di Discord!\nTi è stato dato il ruolo {ruolo.mention}", color=discord.Color.green())
    await canale.send(member.mention, embed=embed)

# ===== COMANDI =====
@tree.command(name="setup_ticket", description="Manda il pannello ticket")
async def setup_ticket(interaction: discord.Interaction):
    if not is_staff(interaction, NOME_RUOLO_ASSISTENZA): return await interaction.response.send_message("❌ Non hai permessi", ephemeral=True)
    canale = get_canale(interaction.guild, NOME_CANALE_TICKET)
    embed = discord.Embed(title="🎟️ ASSISTENZA S.I.D.", description="Hai bisogno di aiuto? Apri un ticket qui sotto", color=discord.Color.blue())
    await canale.send(embed=embed, view=TicketButton())
    await interaction.response.send_message("✅ Pannello inviato", ephemeral=True)

@tree.command(name="segnalazione", description="Segnala un utente")
@app_commands.describe(utente="Utente da segnalare", motivo="Motivo", durata="Es: 90g o perm", livello="Livello pericolosità", prove="Link screenshot")
@app_commands.choices(livello=[
    app_commands.Choice(name="🔴 Alta", value="alta"),
    app_commands.Choice(name="🟠 Media", value="media"),
    app_commands.Choice(name="🟡 Bassa", value="bassa")
])
async def segnalazione(interaction: discord.Interaction, utente: discord.Member, motivo: str, durata: str, livello: app_commands.Choice[str], prove: str):
    if not is_staff(interaction, NOME_RUOLO_STAFF_SEGNALAZIONE): return await interaction.response.send_message("❌ Solo Staff Segnalazione", ephemeral=True)

    if durata.lower() == "perm": scadenza = None
    elif durata.endswith("g"): giorni = int(durata[:-1]); scadenza = datetime.datetime.now() + datetime.timedelta(days=giorni)
    else: return await interaction.response.send_message("❌ Usa formato 90g oppure perm", ephemeral=True)

    canale = get_canale(interaction.guild, NOME_CANALE_SEGNALAZIONI)
    embed = discord.Embed(title="📝 NUOVA SEGNALAZIONE", color=discord.Color.red())
    embed.add_field(name="ID UTENTE", value=f"{utente.mention} - `{utente.id}`", inline=False)
    embed.add_field(name="MOTIVO", value=motivo, inline=False)
    embed.add_field(name="DURATA", value=f"{durata} - Scade il {scadenza.strftime('%d/%m/%y %H:%M')}" if scadenza else "PERMANENTE", inline=False)
    embed.add_field(name="LIVELLO", value=livello.name, inline=False)
    embed.add_field(name="PROVE (Link)", value=prove, inline=False)
    embed.set_footer(text=f"Segnalato da {interaction.user.name}")
    msg = await canale.send(embed=embed)

    if scadenza:
        data = carica_segnalazioni()
        data.append({"user_id": utente.id, "msg_id": msg.id, "scadenza": scadenza.isoformat()})
        salva_segnalazioni(data)

    await interaction.response.send_message("✅ Segnalazione inviata", ephemeral=True)

@tree.command(name="verifica", description="Verifica se un utente è segnalato")
@app_commands.describe(utente="Utente da verificare")
async def verifica(interaction: discord.Interaction, utente: discord.Member):
    data = carica_segnalazioni()
    attive = [s for s in data if s["user_id"] == utente.id]
    if not attive:
        await interaction.response.send_message(f"✅ {utente.mention} non è pericoloso e risulta pulito", ephemeral=True)
    else:
        await interaction.response.send_message(f"⚠️ {utente.mention} ha {len(attive)} segnalazione/i attiva/e", ephemeral=True)

@tree.command(name="recensione", description="Lascia una recensione a uno staffer")
@app_commands.describe(staffer="Staffer", info="Info", voto="1-5")
@app_commands.choices(voto=[app_commands.Choice(name=f"{i}⭐", value=i) for i in range(1,6)])
async def recensione(interaction: discord.Interaction, staffer: discord.Member, info: str, voto: app_commands.Choice[int]):
    canale = get_canale(interaction.guild, NOME_CANALE_RECENSIONI)
    embed = discord.Embed(title="⭐ NUOVA RECENSIONE", color=discord.Color.gold())
    embed.add_field(name="Staffer", value=staffer.mention, inline=False)
    embed.add_field(name="Info", value=info, inline=False)
    embed.add_field(name="Recensione", value=f"{voto.value}⭐", inline=False)
    embed.set_footer(text=f"Recensito da {interaction.user.name}")
    await canale.send(embed=embed)
    await interaction.response.send_message("✅ Grazie per la recensione!", ephemeral=True)

@tasks.loop(hours=24)
async def pulisci_segnalazioni():
    data = carica_segnalazioni()
    nuove = []
    for seg in data:
        if datetime.datetime.now() >= datetime.datetime.fromisoformat(seg["scadenza"]):
            try:
                for guild in bot.guilds:
                    canale = get_canale(guild, NOME_CANALE_SEGNALAZIONI)
                    msg = await canale.fetch_message(seg["msg_id"])
                    await msg.delete()
            except: pass
        else: nuove.append(seg)
    salva_segnalazioni(nuove)

import os
bot.run(os.getenv("DISCORD_TOKEN"))
