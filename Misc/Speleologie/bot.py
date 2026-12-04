"""Spéléologie — bot Discord du challenge Misc/Speleologie (voir README.md).

Un seul bot pour tout le CTF, mais un flag par équipe : chaque équipe voyait sur CTFd son
propre code et le passait à `/start`. Le bot lit le flag de l'équipe dans
dist/<code>/flag.txt (dist/<code> -> <team_id>, un lien symbolique).

Une partie par utilisateur Discord, toutes en parallèle (un nouveau /start remplace la
partie en cours, comme le bot Berger) ; tous les messages du jeu sont éphémères (seul le
joueur les voit), le flag en particulier.
"""
import asyncio
import json
import os
import re
import sys
import time
from pathlib import Path

import discord
from discord import app_commands

from maze import draw_maze, generate_maze, verify_solution

# ─────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
DIST_DIR = Path(os.getenv("DIST_DIR", "/challenge/dist"))
# Facultatif : IDs de serveurs séparés par des virgules (ex. dev + prod). Les commandes y
# sont synchronisées serveur par serveur (instantané) au lieu d'une synchronisation globale
# qui peut mettre jusqu'à une heure à apparaître, et n'existent alors que sur ces serveurs.
# Vide : commandes globales, sur tous les serveurs où le bot est invité.
GUILD_IDS = [int(g) for g in re.split(r"[,\s]+", os.getenv("DISCORD_GUILD_ID", "")) if g]

COUNTDOWN = 10   # secondes avant que la lampe frontale du joueur ne s'éteigne
# Même forme que secrets.token_hex(6) (provision_flags) : rejette aussi tout chemin.
CODE_RE = re.compile(r"[0-9a-f]{12}")
# ─────────────────────────────────────────

if not DISCORD_TOKEN:
    print("DISCORD_TOKEN manquant (fichier .env du bot, voir README.md)", file=sys.stderr, flush=True)
    time.sleep(60)  # évite une boucle de redémarrage serrée (restart: unless-stopped)
    sys.exit(1)

intents = discord.Intents.default()
client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)

# user_id Discord -> partie en cours. Tout tourne dans une seule boucle asyncio : pas
# besoin de verrou tant qu'aucun `await` ne sépare une lecture de l'écriture associée.
games: dict[int, dict] = {}


def log(event: str, interaction: discord.Interaction, **fields) -> None:
    """Une ligne JSON par évènement sur stdout (collectée par alloy -> Loki)."""
    print(json.dumps({"event": event, "discord_user": interaction.user.id,
                      "discord_name": str(interaction.user), **fields}), flush=True)


def lookup_team(code: str):
    """code saisi -> (team_id, flag), ou None si le code est inconnu."""
    m = CODE_RE.search(code.strip().lower())
    if not m:
        return None
    team_dir = DIST_DIR / m.group(0)
    try:
        flag = (team_dir / "flag.txt").read_text().strip()
        team_id = os.readlink(team_dir)
    except OSError:
        return None
    return (team_id, flag) if flag else None


def end_game(user_id: int) -> dict | None:
    game = games.pop(user_id, None)
    if game and game["timeout_task"] and not game["timeout_task"].done():
        game["timeout_task"].cancel()
    return game


# ── /rules ────────────────────────────────────────────────────────────────────
@tree.command(name="rules", description="Affiche les règles du challenge Spéléologie")
async def rules(interaction: discord.Interaction):
    embed = discord.Embed(title="🔦  Règles — Le gouffre", color=0xd3af37)
    embed.add_field(name="Objectif",
        value="Tu es au fond du gouffre. Remonte de la **corde (case verte)** jusqu'à la "
              "**sortie (case rouge)** à travers le réseau de galeries.",
        inline=False)
    embed.add_field(name="▶️  Lancer une partie",
        value="Tape `/start` avec le **code de ton équipe** (affiché sur le challenge, sur CTFd). "
              "Un nouveau `/start` remplace la partie en cours.",
        inline=False)
    embed.add_field(name="🔋  Temps imparti",
        value=f"Ta lampe frontale n'a plus que **{COUNTDOWN} secondes** de batterie pour "
              "soumettre ta réponse.",
        inline=False)
    embed.add_field(name="📨  Soumettre une solution",
        value=(
            "Utilise `/sol` avec ton chemin :\n"
            "```/sol d-b-g-b-d-h-d-g-b-g-h-d```\n"
            "Les directions sont : `h` = haut · `b` = bas · `d` = droite · `g` = gauche\n"
            "Sépare chaque direction par un `-` (ou un espace, une virgule, ou rien)."
        ),
        inline=False)
    embed.add_field(name="🏆  Victoire",
        value="Si ton chemin est correct, le flag de ton équipe te sera révélé !",
        inline=False)
    embed.add_field(name="💀  Défaite",
        value="Mauvais chemin ou lampe éteinte → tu restes coincé dans le noir !",
        inline=False)
    embed.set_footer(text="Spéléologie · PYR-CTF 2026")
    await interaction.response.send_message(embed=embed, ephemeral=True)


# ── /start ────────────────────────────────────────────────────────────────────
@tree.command(name="start", description="Descends dans le gouffre (remet ta partie à zéro)")
@app_commands.describe(code="Le code de ton équipe, affiché sur le challenge dans CTFd")
async def start(interaction: discord.Interaction, code: str):
    uid = interaction.user.id
    team = lookup_team(code)
    if team is None:
        log("bad_code", interaction)
        await interaction.response.send_message(
            "❌ Code d'équipe inconnu. Copie-le depuis le challenge sur CTFd.", ephemeral=True)
        return
    team_id, flag = team

    # Comme le bot Berger, un /start remplace la partie en cours (son compte à rebours est
    # annulé). La place est réservée avant le premier await : un /sol qui arrive pendant la
    # génération ne trouve pas de partie, et un second /start concurrent la remplace à son tour.
    end_game(uid)
    slot = {"timeout_task": None}
    games[uid] = slot
    try:
        await interaction.response.defer(ephemeral=True, thinking=True)
        grid, entry, exit_pos = generate_maze()
        image = draw_maze(grid)
        lamp_off_at = int(time.time()) + COUNTDOWN
        await interaction.followup.send(
            "🪨 **Voici le plan des galeries !**\n"
            f"🔦 **Ta lampe faiblit !** Elle s'éteint <t:{lamp_off_at}:R>.",
            file=discord.File(image, filename="gouffre.png"),
            ephemeral=True,
        )
    except Exception:
        if games.get(uid) is slot:
            games.pop(uid, None)
        raise

    if games.get(uid) is not slot:
        return  # un /start plus récent a pris la place pendant l'envoi

    # Le délai court à partir du moment où l'image est envoyée.
    games[uid] = {
        "grid": grid, "entry": entry, "exit": exit_pos,
        "team_id": team_id, "flag": flag,
        "deadline": time.monotonic() + COUNTDOWN,
        "timeout_task": asyncio.create_task(run_countdown(interaction, uid)),
    }
    log("start", interaction, team_id=team_id)


async def run_countdown(interaction: discord.Interaction, uid: int):
    try:
        await asyncio.sleep(COUNTDOWN)
    except asyncio.CancelledError:
        return
    game = games.get(uid)
    if game is None or game["timeout_task"] is not asyncio.current_task():
        return
    games.pop(uid, None)
    log("timeout", interaction, team_id=game["team_id"])
    await interaction.followup.send("🪫 **Lampe éteinte !** — Te voilà coincé dans le noir...", ephemeral=True)


# ── /sol ──────────────────────────────────────────────────────────────────────
@tree.command(name="sol", description="Soumets ton chemin vers la sortie du gouffre")
@app_commands.describe(chemin='Exemple : "d-b-g-h-d" (h=haut, b=bas, d=droite, g=gauche)')
async def sol(interaction: discord.Interaction, chemin: str):
    game = games.get(interaction.user.id)
    if game is None or "grid" not in game:
        await interaction.response.send_message(
            "❌ Aucune partie en cours. Lance `/start` d'abord !", ephemeral=True)
        return
    end_game(interaction.user.id)

    if time.monotonic() > game["deadline"]:
        log("late", interaction, team_id=game["team_id"])
        await interaction.response.send_message(
            "🪫 **Trop tard !** — Ta lampe s'est éteinte avant la sortie.", ephemeral=True)
        return

    if verify_solution(game["grid"], game["entry"], game["exit"], chemin.strip()):
        log("win", interaction, team_id=game["team_id"])
        await interaction.response.send_message(
            "✅ **Bravo !** Tu revois la lumière du jour ! ☀️\n"
            f"🏆 Voici le flag de ton équipe : `{game['flag']}`",
            ephemeral=True,
        )
    else:
        log("wrong", interaction, team_id=game["team_id"])
        await interaction.response.send_message(
            "❌ **Cul-de-sac...** Ta lampe s'éteint au fond d'une galerie. 🪫", ephemeral=True)


# ── Démarrage ─────────────────────────────────────────────────────────────────
async def sync_guild(gid: int) -> None:
    guild = discord.Object(id=gid)
    tree.copy_global_to(guild=guild)
    try:
        await tree.sync(guild=guild)
    except discord.HTTPException as e:
        # Bot pas (encore) invité sur ce serveur, ou sans le scope applications.commands :
        # on continue avec les autres (on_guild_join resynchronise à l'invitation).
        print(f"Synchro des commandes impossible sur le serveur {gid} : {e}", flush=True)


@client.event
async def on_guild_join(guild: discord.Guild):
    if guild.id in GUILD_IDS:
        await sync_guild(guild.id)


@client.event
async def on_ready():
    if GUILD_IDS:
        for gid in GUILD_IDS:
            await sync_guild(gid)
    else:
        await tree.sync()
    print(f"Spéléologie connecté en tant que {client.user}", flush=True)
    await client.change_presence(activity=discord.Game("🔦 Explore le gouffre"))


client.run(DISCORD_TOKEN)
