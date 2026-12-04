"""Berger — bot Discord des challenges Pwn/BrebisGaleuses (niveau 1) et Pwn/Estive (niveau 2),
voir leurs README.md.

Un seul bot pour tout le CTF, un flag par équipe : chaque équipe voyait sur CTFd son propre
code et le passait à `/start`. Le bot lit le flag dans dist/<code>/flag.txt
(dist/<code> -> <team_id>, un lien symbolique ; même mécanisme que Misc/Speleologie).

Le code détermine le niveau : il est cherché dans le dist/ de Brebis Galeuses (niveau 1),
puis dans celui d'Estive (niveau 2), chaque challenge CTFd ayant ses propres codes. Une
partie par niveau et par utilisateur Discord, en mémoire (un redémarrage du bot remet tout
le monde à zéro : il suffit de refaire /start) ; /start choisit le niveau en cours.
/rules, /troupeau et /acheter suivent le niveau en cours. Tous les messages sont éphémères.

Les jeux et leurs vulnérabilités sont dans coop.py (niveau 1) et estive.py (niveau 2) ; ce
fichier n'est que l'adaptateur Discord.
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

import coop
import estive

# ─────────────────────────────────────────
#  CONFIG
# ─────────────────────────────────────────
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
DIST_DIR = Path(os.getenv("DIST_DIR", "/challenge/dist"))
# dist/ d'Estive (Pwn/Estive, sans conteneur à lui) : docker-compose.yml monte son dossier
# en lecture seule. Absent : seuls les codes Estive sont refusés.
ESTIVE_DIST_DIR = Path(os.getenv("ESTIVE_DIST_DIR", "/estive/dist"))
# Facultatif : IDs de serveurs séparés par des virgules (ex. dev + prod). Les commandes y
# sont synchronisées serveur par serveur (instantané) au lieu d'une synchronisation globale
# qui peut mettre jusqu'à une heure à apparaître, et n'existent alors que sur ces serveurs.
# Vide : commandes globales, sur tous les serveurs où le bot est invité.
GUILD_IDS = [int(g) for g in re.split(r"[,\s]+", os.getenv("DISCORD_GUILD_ID", "")) if g]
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

# user_id Discord -> {"niveau": 1|2, 1: coop.Herd, 2: estive.Registre}. Un /start remplace
# la partie de son niveau : les trajets encore en route écrivent dans l'ancien troupeau,
# sans effet sur le nouveau.
players: dict[int, dict] = {}
NIVEAUX = {1: "Brebis Galeuses", 2: "Estive"}


def log(event: str, interaction: discord.Interaction, **fields) -> None:
    """Une ligne JSON par évènement sur stdout (collectée par alloy -> Loki)."""
    print(json.dumps({"event": event, "discord_user": interaction.user.id,
                      "discord_name": str(interaction.user), **fields}), flush=True)


def lookup_team(code: str):
    """code saisi -> (niveau, team_id, flag), ou None si le code est inconnu."""
    m = CODE_RE.search(code.strip().lower())
    if not m:
        return None
    for niveau, dist in ((1, DIST_DIR), (2, ESTIVE_DIST_DIR)):
        team_dir = dist / m.group(0)
        try:
            flag = (team_dir / "flag.txt").read_text().strip()
            team_id = os.readlink(team_dir)
        except OSError:
            continue
        if flag:
            return niveau, team_id, flag
    return None


async def reply(interaction: discord.Interaction, text: str) -> None:
    await interaction.response.send_message(text, ephemeral=True)


def current_level(interaction: discord.Interaction) -> int | None:
    p = players.get(interaction.user.id)
    return p["niveau"] if p else None


async def get_game(interaction: discord.Interaction, niveau: int):
    """La partie du joueur au niveau demandé, s'il y joue en ce moment ; sinon un message."""
    p = players.get(interaction.user.id)
    if p is None:
        await reply(interaction, "❌ Tu n'as pas encore de troupeau. Lance `/start` avec le code de ton équipe !")
        return None
    if p["niveau"] != niveau:
        if niveau == 1:
            msg = "⛰️ À l'estive, on ne fait plus la transhumance : cette commande sert à Brebis Galeuses."
        else:
            msg = "🐑 Pas encore : ça se passe à l'estive (le challenge suivant, avec son propre code)."
        await reply(interaction, msg)
        return None
    return p[niveau]


async def get_herd(interaction: discord.Interaction) -> coop.Herd | None:
    return await get_game(interaction, 1)


def describe(herd: coop.Herd) -> str:
    free = coop.MAX_DOGS - herd.trips
    return (f"🏠 Bergerie : **{herd.pastures['bergerie']}** 🐑\n"
            f"⛰️ Estive : **{herd.pastures['estive']}** 🐑\n"
            f"🐕 Chiens disponibles : **{free}**/{coop.MAX_DOGS}")


# ── /rules ────────────────────────────────────────────────────────────────────
@tree.command(name="rules", description="Affiche les règles de la coopérative")
async def rules(interaction: discord.Interaction):
    if current_level(interaction) == 2:
        await interaction.response.send_message(embed=rules_estive(), ephemeral=True)
        return
    embed = discord.Embed(title="🐑  La coopérative pastorale", color=0x6b8e23)
    embed.add_field(name="Objectif",
        value=f"La coopérative vend la **Tomme d'Or** contre **{coop.PRICE} brebis**, "
              "à amener à la bergerie.",
        inline=False)
    embed.add_field(name="▶️  Commencer",
        value=f"`/start` avec le **code de ton équipe** (affiché sur CTFd). "
              f"Tu reçois **{coop.START_HERD} brebis** à la bergerie.",
        inline=False)
    embed.add_field(name="🥾  Transhumance",
        value=f"`/monter <nombre>` : de la bergerie vers l'estive.\n"
              f"`/descendre <nombre>` : de l'estive vers la bergerie.\n"
              f"Le chemin prend **{coop.TRIP_SECONDS} secondes**, et chaque troupeau en "
              f"route est mené par un chien. Tu as **{coop.MAX_DOGS} chiens**.",
        inline=False)
    embed.add_field(name="📋  Registre",
        value="`/troupeau` : l'état de ton troupeau.\n`/acheter` : la Tomme d'Or.",
        inline=False)
    embed.set_footer(text="Brebis Galeuses · PYR-CTF 2026")
    await interaction.response.send_message(embed=embed, ephemeral=True)


def rules_estive() -> discord.Embed:
    embed = discord.Embed(title="⛰️  L'estive", color=0x4682b4)
    embed.add_field(name="Objectif",
        value=f"La coopérative échange la **Tomme d'Or** contre un **bon d'achat d'au moins "
              f"{estive.PRIX_TOMME} écus**.",
        inline=False)
    embed.add_field(name="📒  Le registre",
        value=f"Le berger note tout dans un registre de **{estive.SLOTS} cases**, au crayon. "
              f"Tu commences avec 5 brebis, ton chien **{estive.NOM_CHIEN}** et "
              f"**{estive.START_ECUS} écus**. `/troupeau` : le registre.",
        inline=False)
    embed.add_field(name="🐕  Le chien",
        value=f"`/garder <chien> <brebis>` : le chien garde une brebis.\n"
              f"`/nourrir <chien> <ration>` : il la mène au pré (+ration kg, "
              f"{estive.COUT_REPAS} écu le repas, {estive.POIDS_MAX} kg au plus).",
        inline=False)
    embed.add_field(name="💰  Le marché",
        value=f"`/vendre <case>` : une brebis, {estive.PRIX_VENTE} écus.\n"
              f"`/cooperative <montant>` : un bon d'achat, payé en écus.\n"
              f"`/acheter` : la Tomme d'Or.",
        inline=False)
    embed.set_footer(text="Estive · PYR-CTF 2026")
    return embed


# ── /start ────────────────────────────────────────────────────────────────────
@tree.command(name="start", description="Reçois ton troupeau (remet ta partie à zéro)")
@app_commands.describe(code="Le code de ton équipe, affiché sur le challenge dans CTFd")
async def start(interaction: discord.Interaction, code: str):
    team = lookup_team(code)
    if team is None:
        log("bad_code", interaction)
        await reply(interaction, "❌ Code d'équipe inconnu. Copie-le depuis le challenge sur CTFd.")
        return
    niveau, team_id, flag = team
    p = players.setdefault(interaction.user.id, {"niveau": niveau})
    p["niveau"] = niveau
    if niveau == 2:
        p[2] = estive.Registre.nouveau(team_id, flag)
        log("start", interaction, team_id=team_id, niveau=2)
        await reply(interaction,
            f"⛰️ Bienvenue à l'estive. Le berger t'ouvre son registre : 5 brebis, "
            f"{estive.NOM_CHIEN} et **{estive.START_ECUS}** écus.\n"
            f"La coopérative veut un bon d'au moins **{estive.PRIX_TOMME}** écus pour la Tomme d'Or. "
            "`/rules` pour les règles.")
        return
    p[1] = coop.Herd(team_id=team_id, flag=flag)
    log("start", interaction, team_id=team_id, niveau=1)
    await reply(interaction,
        f"🐑 Le vieux berger te confie **{coop.START_HERD} brebis**. Elles t'attendent à la bergerie.\n"
        f"La coopérative t'échange la Tomme d'Or contre **{coop.PRICE}** brebis. Bon courage !")


# ── /troupeau ─────────────────────────────────────────────────────────────────
@tree.command(name="troupeau", description="Consulte le registre de ton troupeau")
async def troupeau(interaction: discord.Interaction):
    if current_level(interaction) == 2:
        reg = await get_game(interaction, 2)
        if reg:
            await reply(interaction, "📒 **Registre de l'estive**\n" + "\n".join(reg.lignes()))
        return
    herd = await get_herd(interaction)
    if herd:
        await reply(interaction, "📋 **Registre du berger**\n" + describe(herd))


# ── /monter, /descendre ───────────────────────────────────────────────────────
async def move(interaction: discord.Interaction, src: str, dst: str, n: int, verb: str):
    herd = await get_herd(interaction)
    if herd is None:
        return
    try:
        trip = coop.depart(herd, src, dst, n)
    except coop.Refused as e:
        await reply(interaction, f"❌ {e}")
        return
    eta = int(time.time()) + coop.TRIP_SECONDS
    # Le trajet tourne en tâche de fond : il doit arriver même si l'envoi du message échoue.
    task = asyncio.create_task(coop.arrive(trip))
    try:
        await reply(interaction, f"🥾 **{n}** brebis {verb}, arrivée <t:{eta}:R>.")
    finally:
        raced = await task
    log("trip", interaction, team_id=herd.team_id, src=src, dst=dst, n=n,
        raced=raced, total=herd.total)
    await interaction.followup.send(
        f"✅ **{n}** brebis sont arrivées à la {dst}.\n" + describe(herd), ephemeral=True)


@tree.command(name="monter", description="Mène des brebis de la bergerie à l'estive")
@app_commands.describe(nombre="Nombre de brebis à mener")
async def monter(interaction: discord.Interaction, nombre: app_commands.Range[int, 1, 10**12]):
    await move(interaction, "bergerie", "estive", nombre, "montent vers l'estive")


@tree.command(name="descendre", description="Ramène des brebis de l'estive à la bergerie")
@app_commands.describe(nombre="Nombre de brebis à ramener")
async def descendre(interaction: discord.Interaction, nombre: app_commands.Range[int, 1, 10**12]):
    await move(interaction, "estive", "bergerie", nombre, "descendent vers la bergerie")


# ── /acheter ──────────────────────────────────────────────────────────────────
@tree.command(name="acheter", description="Échange tes brebis contre la Tomme d'Or")
async def acheter(interaction: discord.Interaction):
    if current_level(interaction) == 2:
        await acheter_estive(interaction)
        return
    herd = await get_herd(interaction)
    if herd is None:
        return
    try:
        flag = coop.buy(herd)
    except coop.Refused as e:
        log("buy_refused", interaction, team_id=herd.team_id, total=herd.total)
        await reply(interaction, f"❌ {e}")
        return
    log("win", interaction, team_id=herd.team_id)
    await reply(interaction,
        "🧀 **La Tomme d'Or est à toi !** Le berger se gratte la tête en recomptant son registre...\n"
        f"🏆 Flag de ton équipe : `{flag}`")


async def acheter_estive(interaction: discord.Interaction):
    reg = await get_game(interaction, 2)
    if reg is None:
        return
    try:
        flag = reg.acheter()
    except estive.Refused as e:
        log("estive_buy_refused", interaction, team_id=reg.team_id)
        await reply(interaction, f"❌ {e}")
        return
    log("estive_win", interaction, team_id=reg.team_id)
    await reply(interaction,
        "🧀 **La Tomme d'Or est à toi !** Le berger relit son registre, gomme, réécrit... "
        f"et ne comprend toujours pas.\n🏆 Flag de ton équipe : `{flag}`")


# ── Estive : /garder, /nourrir, /vendre, /cooperative ─────────────────────────
async def estive_action(interaction: discord.Interaction, event: str, action, ok, **fields):
    reg = await get_game(interaction, 2)
    if reg is None:
        return
    try:
        result = action(reg)
    except estive.Refused as e:
        await reply(interaction, f"❌ {e}")
        return
    extra = {}
    if event == "estive_feed":
        case, kind = result
        extra = {"case": case, "kind": kind, "uaf": kind != estive.BREBIS,
                 "value": reg.cases[case][2]}
    log(event, interaction, team_id=reg.team_id, **fields, **extra)
    await reply(interaction, ok(result) + "\n" + reg.lignes()[-1])


@tree.command(name="garder", description="Estive : ton chien garde une brebis")
@app_commands.describe(chien="Case du chien", brebis="Case de la brebis")
async def garder(interaction: discord.Interaction, chien: app_commands.Range[int, 0, 99],
                 brebis: app_commands.Range[int, 0, 99]):
    await estive_action(interaction, "estive_guard", lambda r: r.garder(chien, brebis),
        lambda _: f"🐕 {estive.NOM_CHIEN} garde la case n°{brebis}.", chien=chien, target=brebis)


@tree.command(name="nourrir", description="Estive : ton chien mène la brebis qu'il garde au pré")
@app_commands.describe(chien="Case du chien", ration="Ration en kg")
async def nourrir(interaction: discord.Interaction, chien: app_commands.Range[int, 0, 99],
                  ration: app_commands.Range[int, 1, 10**6]):
    await estive_action(interaction, "estive_feed", lambda r: r.nourrir(chien, ration),
        lambda res: f"🌿 {estive.NOM_CHIEN} revient du pré (case n°{res[0]}, +{ration}).",
        ration=ration)


@tree.command(name="vendre", description="Estive : vends une brebis au marché")
@app_commands.describe(case="Case de la brebis")
async def vendre(interaction: discord.Interaction, case: app_commands.Range[int, 0, 99]):
    await estive_action(interaction, "estive_sell", lambda r: r.vendre(case),
        lambda prix: f"💰 Brebis vendue {prix} écus. Le berger gomme la case n°{case}.", case=case)


@tree.command(name="cooperative", description="Estive : achète un bon d'achat à la coopérative")
@app_commands.describe(montant="Montant du bon, en écus")
async def cooperative(interaction: discord.Interaction, montant: app_commands.Range[int, 1, 10**6]):
    await estive_action(interaction, "estive_voucher", lambda r: r.cooperative(montant),
        lambda idx: f"🎟️ Bon de {montant} écus, inscrit en case n°{idx}.", montant=montant)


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
    print(f"Berger connecté en tant que {client.user}", flush=True)
    await client.change_presence(activity=discord.Game("🐑 Compte ses brebis"))


client.run(DISCORD_TOKEN)
