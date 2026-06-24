import asyncio
import json
import os
import re
import time
from collections import defaultdict
from datetime import timedelta
from io import BytesIO

import discord
from discord import app_commands
from discord.ext import commands

from converter import (
    clean_channel_name, convert_to_style, to_small_caps,
    to_regular, STYLE_META, add_prefix, needs_prefix,
    style_with_prefix, clean_style_with_prefix, split_emoji_prefix,
    _is_emoji
)

STYLE_CHOICES = [
    app_commands.Choice(name=label, value=key)
    for key, label in STYLE_META
]

# ── Anti-raid / Anti-spam state ──────────────────────────
RAID_CREATE = defaultdict(list)  # user_id -> [timestamps]
RAID_DELETE = defaultdict(list)  # user_id -> [timestamps]
MEDIA_SPAM = defaultdict(list)   # user_id -> [(channel_id, timestamp)]
RAID_THRESHOLD = 3
RAID_WINDOW = 10

SPAM_LOG = defaultdict(list)  # user_id -> [timestamps]
SPAM_THRESHOLD = 5
SPAM_WINDOW = 3
SPAM_MUTE_SECS = 600

MEDIA_THRESHOLD = 3
MEDIA_WINDOW = 8

INVITE_TIMEOUT_SECS = 1800
NUKE_TIMEOUT_SECS = 3600

REACTION_ROLES_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), 'reaction_roles.json'
)
reaction_roles: dict = {}

DANGER_KEYWORDS = [
    'nuke', 'raid', 'crash', 'dox', 'doxx', 'ip grabber',
    'token grabber', 'webhook nuke', 'mass dm', 'mass report',
    'discord nuker', 'nuke bot', 'raid bot', 'server nuke',
    'ddos', 'bomb', 'exploit', 'hack', 'massban',
]

DANGER_KEYWORD_PATTERN = re.compile(
    r'\b(' + '|'.join(re.escape(w) for w in DANGER_KEYWORDS) + r')\b',
    re.IGNORECASE
)

DISCORD_INVITE = re.compile(
    r'(?:discord\.(?:gg|com|app|media|new|gift)|discordapp\.com)'
    r'(?:\/|%2F)'
    r'(?:invite\/|invite%2F)?'
    r'([\w\-]+)',
    re.IGNORECASE
)

AUTHORIZED_IDS = set()


class FontBot(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        intents.message_content = True
        super().__init__(command_prefix='!', intents=intents)

    async def setup_hook(self):
        load_reaction_roles()
        await self.tree.sync()
        print(f'Bot conectado como {self.user}')


bot = FontBot()


# ── Permission helpers ───────────────────────────────────

PERM_NAMES = {
    'manage_channels': 'Gestionar canales',
    'manage_messages': 'Gestionar mensajes',
    'ban_members': 'Banear miembros',
    'kick_members': 'Expulsar miembros',
    'moderate_members': 'Moderar miembros',
    'manage_webhooks': 'Gestionar webhooks',
    'administrator': 'Administrador',
}


async def check_perms(interaction, *perms):
    if not interaction.guild:
        await interaction.response.send_message('Este comando solo funciona en servidores.', ephemeral=True)
        return False
    for perm in perms:
        if not getattr(interaction.user.guild_permissions, perm, False):
            name = PERM_NAMES.get(perm, perm)
            await interaction.response.send_message(f'Necesitas permiso "{name}".', ephemeral=True)
            return False
    return True


def format_reason(interaction, reason=None):
    author = interaction.user
    base = f'Acción por {author} (ID: {author.id})'
    if reason:
        base += f' — Razón: {reason}'
    return base


# ── Channel rename helper ────────────────────────────────

async def rename_channels(interaction, rename_fn):
    guild = interaction.guild
    pending = []
    for channel in guild.channels:
        new = rename_fn(channel.name)
        if new and new != channel.name:
            pending.append((channel, new))

    if not pending:
        await interaction.followup.send('✅ No hay canales que cambiar.', ephemeral=True)
        return

    changes = []
    errors = []

    async def edit_one(ch, name):
        try:
            await ch.edit(name=name)
            return (True, ch.name, name)
        except discord.Forbidden:
            return (False, ch.name, None)
        except discord.HTTPException:
            return (False, None, None)

    results = await asyncio.gather(*[edit_one(ch, name) for ch, name in pending])

    for ok, old, name in results:
        if ok:
            changes.append(f'#{old} → #{name}')
        elif old:
            errors.append(f'#{old} (sin permisos)')

    summary = f'✅ Canales cambiados: {len(changes)}'
    if errors:
        summary += f'\n⚠️ Errores: {len(errors)}'
    if changes:
        MAX = 10
        preview = '\n'.join(changes[:MAX])
        if len(changes) > MAX:
            preview += f'\n... y {len(changes) - MAX} más'
        summary += f'\n```{preview}```'

    await interaction.followup.send(summary, ephemeral=True)


async def rename_roles(interaction, rename_fn):
    guild = interaction.guild
    me = guild.me
    pending = []

    for role in guild.roles:
        if role.is_default() or role.managed:
            continue
        if role >= me.top_role:
            continue
        new = rename_fn(role.name)
        if new and new != role.name:
            pending.append((role, new))

    if not pending:
        await interaction.followup.send('✅ No hay roles que cambiar.', ephemeral=True)
        return

    changes = []
    errors = []

    async def edit_one(role, name):
        try:
            await role.edit(name=name)
            return (True, role.name, name)
        except discord.Forbidden:
            return (False, role.name, None)
        except discord.HTTPException:
            return (False, None, None)

    results = await asyncio.gather(*[edit_one(r, n) for r, n in pending])

    for ok, old, name in results:
        if ok:
            changes.append(f'{old} → {name}')
        elif old:
            errors.append(f'{old} (sin permisos)')

    summary = f'✅ Roles cambiados: {len(changes)}'
    if errors:
        summary += f'\n⚠️ Errores: {len(errors)}'
    if changes:
        MAX = 10
        preview = '\n'.join(changes[:MAX])
        if len(changes) > MAX:
            preview += f'\n... y {len(changes) - MAX} más'
        summary += f'\n```{preview}```'

    await interaction.followup.send(summary, ephemeral=True)


def _is_authorized(user_id):
    return user_id in AUTHORIZED_IDS


# ── Reaction roles persistence ──────────────────────────

def load_reaction_roles():
    global reaction_roles
    if os.path.exists(REACTION_ROLES_FILE):
        try:
            with open(REACTION_ROLES_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
            reaction_roles = {int(k): v for k, v in data.items()}
        except Exception as e:
            print(f'Error loading reaction roles: {e}')
            reaction_roles = {}
    else:
        reaction_roles = {}


def save_reaction_roles():
    try:
        with open(REACTION_ROLES_FILE, 'w', encoding='utf-8') as f:
            json.dump(reaction_roles, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f'Error saving reaction roles: {e}')


# ── Slash commands: estilos ──────────────────────────────

@bot.tree.command(name='convertir', description='Convierte TODOS los canales a small caps')
async def convertir(interaction: discord.Interaction):
    if not await check_perms(interaction, 'manage_channels'):
        return
    await interaction.response.defer(ephemeral=True)
    await rename_channels(interaction, to_small_caps)


@bot.tree.command(name='limpiar', description='Elimina brackets, barras, separadores — solo emojis + letras + números')
async def limpiar(interaction: discord.Interaction):
    if not await check_perms(interaction, 'manage_channels'):
        return
    await interaction.response.defer(ephemeral=True)

    def apply(text):
        prefix, body = split_emoji_prefix(text)
        cleaned = clean_channel_name(body)
        return prefix + cleaned

    await rename_channels(interaction, apply)


@bot.tree.command(name='estilo', description='Cambia todos los canales a un estilo de letra específico')
@app_commands.describe(estilo='El estilo de letra a aplicar', prefijo='Añadir 🔐︱ a canales sin emoji')
@app_commands.choices(estilo=STYLE_CHOICES)
async def estilo(interaction: discord.Interaction, estilo: app_commands.Choice[str], prefijo: bool = False):
    if not await check_perms(interaction, 'manage_channels'):
        return
    await interaction.response.defer(ephemeral=True)

    def apply(text):
        result = clean_style_with_prefix(text, estilo.value)
        if prefijo:
            pfx, body = split_emoji_prefix(result)
            result = add_prefix(pfx + body)
        return result

    await rename_channels(interaction, apply)


@bot.tree.command(name='prefijar', description='Añade 🔐︱ a canales que no tengan emoji')
async def prefijar(interaction: discord.Interaction):
    if not await check_perms(interaction, 'manage_channels'):
        return
    await interaction.response.defer(ephemeral=True)
    await rename_channels(interaction, add_prefix)


@bot.tree.command(name='renombrar', description='Limpia + añade prefijo + aplica estilo, todo en uno')
@app_commands.describe(estilo='Estilo de letra a aplicar', prefijo='Añadir 🔐︱ a canales sin emoji')
@app_commands.choices(estilo=STYLE_CHOICES)
async def renombrar(interaction: discord.Interaction, estilo: app_commands.Choice[str], prefijo: bool = True):
    if not await check_perms(interaction, 'manage_channels'):
        return
    await interaction.response.defer(ephemeral=True)

    def apply(text):
        result = clean_style_with_prefix(text, estilo.value)
        if prefijo:
            pfx, body = split_emoji_prefix(result)
            result = add_prefix(pfx + body)
        return result

    await rename_channels(interaction, apply)


# ── Slash commands: moderación ───────────────────────────

@bot.tree.command(name='ban', description='Banea a un usuario del servidor')
@app_commands.describe(usuario='Usuario a banear', razon='Motivo del ban', mensajes='Borrar mensajes de los últimos X días')
async def ban(interaction: discord.Interaction, usuario: discord.Member, razon: str = None, mensajes: int = 0):
    if not await check_perms(interaction, 'ban_members'):
        return

    if _is_authorized(usuario.id):
        await interaction.response.send_message('❌ No puedes banear a un usuario autorizado.', ephemeral=True)
        return

    reason = format_reason(interaction, razon)
    try:
        await usuario.ban(reason=reason, delete_message_days=mensajes)
        await interaction.response.send_message(f'✅ {usuario.mention} baneado.\n`{reason}`', ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message('❌ No tengo permiso para banear a ese usuario.', ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f'❌ Error: {e}', ephemeral=True)


@bot.tree.command(name='kick', description='Expulsa a un usuario del servidor')
@app_commands.describe(usuario='Usuario a expulsar', razon='Motivo de la expulsión')
async def kick(interaction: discord.Interaction, usuario: discord.Member, razon: str = None):
    if not await check_perms(interaction, 'kick_members'):
        return

    if _is_authorized(usuario.id):
        await interaction.response.send_message('❌ No puedes expulsar a un usuario autorizado.', ephemeral=True)
        return

    reason = format_reason(interaction, razon)
    try:
        await usuario.kick(reason=reason)
        await interaction.response.send_message(f'✅ {usuario.mention} expulsado.\n`{reason}`', ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message('❌ No tengo permiso para expulsar a ese usuario.', ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f'❌ Error: {e}', ephemeral=True)


@bot.tree.command(name='timeout', description='Aísla a un usuario (timeout)')
@app_commands.describe(usuario='Usuario a aislar', minutos='Duración en minutos', razon='Motivo')
async def timeout(interaction: discord.Interaction, usuario: discord.Member, minutos: app_commands.Range[int, 1, 40320] = 10, razon: str = None):
    if not await check_perms(interaction, 'moderate_members'):
        return

    if _is_authorized(usuario.id):
        await interaction.response.send_message('❌ No puedes aislar a un usuario autorizado.', ephemeral=True)
        return

    duration = discord.utils.utcnow() + timedelta(minutes=minutos)
    reason = format_reason(interaction, razon)
    try:
        await usuario.timeout(duration, reason=reason)
        await interaction.response.send_message(f'✅ {usuario.mention} aislado por {minutos} min.\n`{reason}`', ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message('❌ No tengo permiso para aislar a ese usuario.', ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f'❌ Error: {e}', ephemeral=True)


@bot.tree.command(name='unban', description='Desbanea a un usuario por ID')
@app_commands.describe(usuario_id='ID del usuario a desbanear', razon='Motivo')
async def unban(interaction: discord.Interaction, usuario_id: str, razon: str = None):
    if not await check_perms(interaction, 'ban_members'):
        return

    try:
        user = discord.Object(id=int(usuario_id))
        reason = format_reason(interaction, razon)
        await interaction.guild.unban(user, reason=reason)
        await interaction.response.send_message(f'✅ Usuario `{usuario_id}` desbaneado.\n`{reason}`', ephemeral=True)
    except discord.NotFound:
        await interaction.response.send_message('❌ Ese usuario no está baneado.', ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f'❌ Error: {e}', ephemeral=True)


@bot.tree.command(name='autorizar', description='Añade un usuario a la lista de autorizados (evita auto-mod)')
@app_commands.describe(usuario='Usuario a autorizar')
async def autorizar(interaction: discord.Interaction, usuario: discord.Member):
    if not await check_perms(interaction, 'administrator'):
        return
    AUTHORIZED_IDS.add(usuario.id)
    await interaction.response.send_message(f'✅ {usuario.mention} autorizado. No será afectado por auto-mod.', ephemeral=True)


# ── Slash commands: categorías ───────────────────────────

@bot.tree.command(name='categorias', description='Cambia SOLO las categorías a letra grande y limpia')
@app_commands.describe(estilo='Estilo de letra para las categorías')
@app_commands.choices(estilo=STYLE_CHOICES)
async def categorias(interaction: discord.Interaction, estilo: app_commands.Choice[str] = None):
    if not await check_perms(interaction, 'manage_channels'):
        return
    await interaction.response.defer(ephemeral=True)

    style = estilo.value if estilo else 'sans_bold'
    guild = interaction.guild
    changes = []
    errors = []

    async def edit_one(cat, name):
        try:
            await cat.edit(name=name)
            return (True, cat.name, name)
        except discord.Forbidden:
            return (False, cat.name, None)
        except discord.HTTPException:
            return (False, None, None)

    pending = []
    for cat in guild.categories:
        regular = to_regular(cat.name)
        cleaned = clean_channel_name(regular)
        cleaned = ''.join(ch for ch in cleaned if not _is_emoji(ch))
        cleaned = re.sub(r' {2,}', ' ', cleaned).strip()
        if not cleaned:
            continue
        new_name = convert_to_style(cleaned, style)
        if new_name != cat.name:
            pending.append((cat, new_name))

    if not pending:
        await interaction.followup.send('✅ No hay categorías que cambiar.', ephemeral=True)
        return

    results = await asyncio.gather(*[edit_one(c, n) for c, n in pending])
    for ok, old, name in results:
        if ok:
            changes.append(f'▸ {old} → {name}')
        elif old:
            errors.append(f'▸ {old} (sin permisos)')

    summary = f'✅ Categorías cambiadas: {len(changes)}'
    if errors:
        summary += f'\n⚠️ Errores: {len(errors)}'
    if changes:
        MAX = 10
        preview = '\n'.join(changes[:MAX])
        if len(changes) > MAX:
            preview += f'\n... y {len(changes) - MAX} más'
        summary += f'\n```{preview}```'

    await interaction.followup.send(summary, ephemeral=True)


# ── Slash commands: utilidad ─────────────────────────────

@bot.tree.command(name='purge', description='Borra mensajes recientes del canal actual')
@app_commands.describe(cantidad='Número de mensajes a borrar (1-100)')
async def purge(interaction: discord.Interaction, cantidad: app_commands.Range[int, 1, 100]):
    if not await check_perms(interaction, 'manage_messages'):
        return
    await interaction.response.defer(ephemeral=True)

    try:
        deleted = await interaction.channel.purge(limit=cantidad)
        await interaction.followup.send(f'✅ {len(deleted)} mensajes borrados.', ephemeral=True)
    except discord.Forbidden:
        await interaction.followup.send('❌ No tengo permiso para borrar mensajes.', ephemeral=True)
    except discord.HTTPException as e:
        await interaction.followup.send(f'❌ Error: {e}', ephemeral=True)


@bot.tree.command(name='preview', description='Previsualiza cómo quedarían los canales con un estilo')
@app_commands.describe(estilo='El estilo de letra a previsualizar', prefijo='Incluir prefijo 🔐︱')
@app_commands.choices(estilo=STYLE_CHOICES)
async def preview(interaction: discord.Interaction, estilo: app_commands.Choice[str] = None, prefijo: bool = False):
    if not await check_perms(interaction, 'manage_channels'):
        return
    await interaction.response.defer(ephemeral=True)

    guild = interaction.guild
    lines = []

    for channel in guild.channels:
        old = channel.name
        if estilo:
            result = clean_style_with_prefix(old, estilo.value)
            if prefijo:
                pfx, body = split_emoji_prefix(result)
                result = add_prefix(pfx + body)
            new = result
        else:
            new = to_small_caps(old)
        if new != old:
            lines.append(f'#{old} → #{new}')

    if not lines:
        await interaction.followup.send('✅ No hay canales que cambiarían.', ephemeral=True)
        return

    MAX = 20
    preview = '\n'.join(lines[:MAX])
    if len(lines) > MAX:
        preview += f'\n... y {len(lines) - MAX} canales más'
    preview += f'\n\nTotal: {len(lines)} canales cambiarían'

    await interaction.followup.send(f'```{preview}```', ephemeral=True)


@bot.tree.command(name='texto', description='Convierte un texto específico al estilo que elijas')
@app_commands.describe(texto='El texto a convertir', estilo='Estilo de letra')
@app_commands.choices(estilo=STYLE_CHOICES)
async def texto(interaction: discord.Interaction, texto: str, estilo: app_commands.Choice[str] = None):
    if estilo:
        regular = to_regular(texto)
        result = convert_to_style(regular, estilo.value)
        label = estilo.name
    else:
        regular = to_regular(texto)
        result = convert_to_style(regular, 'smallcaps')
        label = 'Small Caps'
    await interaction.response.send_message(
        f'**Original:** {texto}\n**{label}:** {result}',
        ephemeral=True
    )


# ── Eventos: anti-raid ───────────────────────────────────

@bot.event
async def on_guild_channel_create(channel):
    guild = channel.guild
    if not guild:
        return

    async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_create):
        if entry.user.bot:
            return
        if _is_authorized(entry.user.id):
            return

        now = time.time()
        user_id = entry.user.id
        RAID_CREATE[user_id].append(now)
        RAID_CREATE[user_id] = [t for t in RAID_CREATE[user_id] if now - t < RAID_WINDOW]

        if len(RAID_CREATE[user_id]) >= RAID_THRESHOLD:
            member = guild.get_member(user_id)
            if member and not _is_authorized(user_id):
                reason = f'Anti-raid: {len(RAID_CREATE[user_id])} canales creados en {RAID_WINDOW}s'
                try:
                    await member.ban(reason=reason)
                    print(f'[RAID] Baneado {member} — {reason}')
                    RAID_CREATE[user_id].clear()
                except Exception as e:
                    print(f'[RAID] Error al banear {member}: {e}')
        break


@bot.event
async def on_guild_channel_delete(channel):
    guild = channel.guild
    if not guild:
        return

    async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_delete):
        if entry.user.bot:
            return
        if _is_authorized(entry.user.id):
            return

        now = time.time()
        user_id = entry.user.id
        RAID_DELETE[user_id].append(now)
        RAID_DELETE[user_id] = [t for t in RAID_DELETE[user_id] if now - t < RAID_WINDOW]

        if len(RAID_DELETE[user_id]) >= RAID_THRESHOLD:
            member = guild.get_member(user_id)
            if member and not _is_authorized(user_id):
                reason = f'Anti-nuke: {len(RAID_DELETE[user_id])} canales borrados en {RAID_WINDOW}s'
                try:
                    await member.ban(reason=reason)
                    print(f'[NUKE] Baneado {member} — {reason}')
                    RAID_DELETE[user_id].clear()
                except Exception as e:
                    print(f'[NUKE] Error al banear {member}: {e}')
        break


# ── Eventos: anti-spam ──────────────────────────────────

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    if _is_authorized(message.author.id):
        return
    if not message.guild:
        return

    user_id = message.author.id
    member = message.author
    guild = message.guild
    now = time.time()

    # ── Discord invite detection ──────────────────────────
    if DISCORD_INVITE.search(message.content):
        reason = 'Anti-invite: Enlace de Discord no autorizado'
        try:
            await member.ban(reason=reason)
            print(f'[INVITE] Baneado {member} — {reason}')
        except Exception as e:
            print(f'[INVITE] Error al banear {member}: {e}')
        try:
            await message.delete()
        except Exception:
            pass
        return

    # ── Dangerous keyword detection ───────────────────────
    if DANGER_KEYWORD_PATTERN.search(message.content):
        match = DANGER_KEYWORD_PATTERN.search(message.content)
        matched_word = match.group(0) if match else 'desconocida'
        reason = f'Anti-ataque: Palabra peligrosa detectada "{matched_word}"'
        try:
            await member.ban(reason=reason)
            print(f'[KEYWORD] Baneado {member} — {reason}')
        except Exception as e:
            print(f'[KEYWORD] Error al banear {member}: {e}')
        try:
            await message.delete()
        except Exception:
            pass
        return

    # ── Media spam (images/files across multiple channels) ──
    if message.attachments:
        MEDIA_SPAM[user_id].append((message.channel.id, now))
        MEDIA_SPAM[user_id] = [(c, t) for c, t in MEDIA_SPAM[user_id] if now - t < MEDIA_WINDOW]

        seen_channels = set(c for c, _ in MEDIA_SPAM[user_id])
        if len(seen_channels) >= MEDIA_THRESHOLD:
            reason = f'Anti-media: Archivos en {len(seen_channels)} canales distintos en {MEDIA_WINDOW}s'
            try:
                await member.ban(reason=reason)
                print(f'[MEDIA] Baneado {member} — {reason}')
            except Exception as e:
                print(f'[MEDIA] Error al banear {member}: {e}')
            MEDIA_SPAM[user_id].clear()
            return

    # ── Text spam detection ───────────────────────────────
    SPAM_LOG[user_id].append(now)
    SPAM_LOG[user_id] = [t for t in SPAM_LOG[user_id] if now - t < SPAM_WINDOW]

    if len(SPAM_LOG[user_id]) >= SPAM_THRESHOLD:
        duration = discord.utils.utcnow() + timedelta(seconds=SPAM_MUTE_SECS)
        reason = f'Anti-spam: {SPAM_THRESHOLD} mensajes en {SPAM_WINDOW}s'
        try:
            await member.timeout(duration, reason=reason)
            print(f'[SPAM] Timeout a {member} — {reason}')
        except Exception as e:
            print(f'[SPAM] Error al aplicar timeout a {member}: {e}')

        SPAM_LOG[user_id].clear()

        try:
            await message.channel.purge(limit=SPAM_THRESHOLD, check=lambda m: m.author.id == user_id)
        except Exception:
            try:
                await message.delete()
            except Exception:
                pass


# ── Slash commands: gestión de roles ─────────────────────

@bot.tree.command(name='rol', description='Asigna un rol a un usuario')
@app_commands.describe(usuario='Usuario del servidor', rol='Rol a asignar')
async def rol(interaction: discord.Interaction, usuario: discord.Member, rol: discord.Role):
    if not await check_perms(interaction, 'manage_roles'):
        return
    if rol.is_default() or rol.managed:
        await interaction.response.send_message('❌ No puedes asignar ese rol.', ephemeral=True)
        return
    if rol >= interaction.user.top_role and interaction.user != interaction.guild.owner:
        await interaction.response.send_message('❌ No puedes asignar un rol superior al tuyo.', ephemeral=True)
        return
    if rol >= interaction.guild.me.top_role:
        await interaction.response.send_message('❌ No tengo permiso para asignar ese rol.', ephemeral=True)
        return
    if rol in usuario.roles:
        await interaction.response.send_message(f'ℹ️ {usuario.mention} ya tiene el rol {rol.mention}.', ephemeral=True)
        return
    try:
        await usuario.add_roles(rol, reason=format_reason(interaction))
        await interaction.response.send_message(f'✅ Rol {rol.mention} asignado a {usuario.mention}.', ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message('❌ No tengo permiso para asignar ese rol.', ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f'❌ Error: {e}', ephemeral=True)


@bot.tree.command(name='rol-quitar', description='Quita un rol a un usuario')
@app_commands.describe(usuario='Usuario del servidor', rol='Rol a quitar')
async def rol_quitar(interaction: discord.Interaction, usuario: discord.Member, rol: discord.Role):
    if not await check_perms(interaction, 'manage_roles'):
        return
    if rol.is_default() or rol.managed:
        await interaction.response.send_message('❌ No puedes quitar ese rol.', ephemeral=True)
        return
    if rol >= interaction.user.top_role and interaction.user != interaction.guild.owner:
        await interaction.response.send_message('❌ No puedes quitar un rol superior al tuyo.', ephemeral=True)
        return
    if rol >= interaction.guild.me.top_role:
        await interaction.response.send_message('❌ No tengo permiso para quitar ese rol.', ephemeral=True)
        return
    if rol not in usuario.roles:
        await interaction.response.send_message(f'ℹ️ {usuario.mention} no tiene el rol {rol.mention}.', ephemeral=True)
        return
    try:
        await usuario.remove_roles(rol, reason=format_reason(interaction))
        await interaction.response.send_message(f'✅ Rol {rol.mention} quitado de {usuario.mention}.', ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message('❌ No tengo permiso para quitar ese rol.', ephemeral=True)
    except Exception as e:
        await interaction.response.send_message(f'❌ Error: {e}', ephemeral=True)


# ── Slash commands: estilos para roles ───────────────────

@bot.tree.command(name='rol-estilo', description='Cambia TODOS los roles a un estilo de letra')
@app_commands.describe(estilo='El estilo de letra a aplicar')
@app_commands.choices(estilo=STYLE_CHOICES)
async def rol_estilo(interaction: discord.Interaction, estilo: app_commands.Choice[str]):
    if not await check_perms(interaction, 'manage_roles'):
        return
    await interaction.response.defer(ephemeral=True)

    def apply(text):
        return clean_style_with_prefix(text, estilo.value)

    await rename_roles(interaction, apply)


@bot.tree.command(name='rol-limpiar', description='Limpia nombres de roles (brackets, separadores)')
async def rol_limpiar(interaction: discord.Interaction):
    if not await check_perms(interaction, 'manage_roles'):
        return
    await interaction.response.defer(ephemeral=True)

    def apply(text):
        prefix, body = split_emoji_prefix(text)
        cleaned = clean_channel_name(body)
        return prefix + cleaned

    await rename_roles(interaction, apply)


@bot.tree.command(name='rol-renombrar', description='Limpia + aplica estilo a todos los roles')
@app_commands.describe(estilo='Estilo de letra a aplicar')
@app_commands.choices(estilo=STYLE_CHOICES)
async def rol_renombrar(interaction: discord.Interaction, estilo: app_commands.Choice[str]):
    if not await check_perms(interaction, 'manage_roles'):
        return
    await interaction.response.defer(ephemeral=True)

    def apply(text):
        return clean_style_with_prefix(text, estilo.value)

    await rename_roles(interaction, apply)


@bot.tree.command(name='rol-preview', description='Previsualiza cómo quedarían los roles con un estilo')
@app_commands.describe(estilo='El estilo de letra a previsualizar')
@app_commands.choices(estilo=STYLE_CHOICES)
async def rol_preview(interaction: discord.Interaction, estilo: app_commands.Choice[str]):
    if not await check_perms(interaction, 'manage_roles'):
        return
    await interaction.response.defer(ephemeral=True)

    guild = interaction.guild
    me = guild.me
    lines = []

    for role in guild.roles:
        if role.is_default() or role.managed:
            continue
        if role >= me.top_role:
            continue
        old = role.name
        result = clean_style_with_prefix(old, estilo.value)
        if result and result != old:
            lines.append(f'{old} → {result}')

    if not lines:
        await interaction.followup.send('✅ No hay roles que cambiarían.', ephemeral=True)
        return

    MAX = 20
    preview = '\n'.join(lines[:MAX])
    if len(lines) > MAX:
        preview += f'\n... y {len(lines) - MAX} roles más'
    preview += f'\n\nTotal: {len(lines)} roles cambiarían'

    await interaction.followup.send(f'```{preview}```', ephemeral=True)


# ── Slash commands: verificación ─────────────────────────

@bot.tree.command(name='verificacion', description='Crea un mensaje de verificación con rol por reacción')
@app_commands.describe(rol='Rol que se asignará al verificarse', emoji='Emoji para reaccionar (por defecto ✅)', mensaje='Mensaje personalizado opcional para el embed')
async def verificacion(interaction: discord.Interaction, rol: discord.Role, emoji: str = '✅', mensaje: str = None):
    if not await check_perms(interaction, 'manage_roles'):
        return
    if rol.is_default() or rol.managed:
        await interaction.response.send_message('❌ No puedes usar ese rol.', ephemeral=True)
        return
    if rol >= interaction.guild.me.top_role:
        await interaction.response.send_message('❌ No tengo permiso para asignar ese rol.', ephemeral=True)
        return

    await interaction.response.defer(ephemeral=True)

    embed = discord.Embed(
        title='🔐 Verificación',
        description=mensaje or f'Reacciona con {emoji} para obtener el rol {rol.mention} y acceder al servidor.',
        color=discord.Color.green()
    )
    embed.set_footer(text=f'{interaction.guild.name} • Verificación')

    try:
        msg = await interaction.channel.send(embed=embed)
        await msg.add_reaction(emoji)
    except discord.Forbidden:
        await interaction.followup.send('❌ No tengo permiso para enviar mensajes o reacciones.', ephemeral=True)
        return
    except Exception as e:
        await interaction.followup.send(f'❌ Error al crear el mensaje: {e}', ephemeral=True)
        return

    guild_id = interaction.guild.id
    gd = reaction_roles.setdefault(guild_id, {})
    key = str(msg.id)
    gd[key] = {'channel_id': interaction.channel.id, 'pairs': [{'emoji': emoji, 'role_id': rol.id}]}
    save_reaction_roles()

    await interaction.followup.send(
        f'✅ Mensaje de verificación creado en {interaction.channel.mention}\n'
        f'Reacción: {emoji} → {rol.mention}',
        ephemeral=True
    )


# ── Slash commands: roles por reacción ───────────────────

@bot.tree.command(name='reaccion-rol', description='Configura un rol por reacción en un mensaje')
@app_commands.describe(canal='Canal donde está el mensaje', mensaje_id='ID del mensaje', emoji='Emoji para reaccionar', rol='Rol a asignar')
async def reaccion_rol(interaction: discord.Interaction, canal: discord.TextChannel, mensaje_id: str, emoji: str, rol: discord.Role):
    if not await check_perms(interaction, 'manage_roles'):
        return
    if rol.is_default() or rol.managed:
        await interaction.response.send_message('❌ No puedes usar ese rol.', ephemeral=True)
        return
    if rol >= interaction.guild.me.top_role:
        await interaction.response.send_message('❌ No tengo permiso para asignar ese rol.', ephemeral=True)
        return

    try:
        msg_id = int(mensaje_id)
        msg = await canal.fetch_message(msg_id)
    except ValueError:
        await interaction.response.send_message('❌ El ID del mensaje no es válido.', ephemeral=True)
        return
    except discord.NotFound:
        await interaction.response.send_message('❌ Mensaje no encontrado en ese canal.', ephemeral=True)
        return
    except Exception as e:
        await interaction.response.send_message(f'❌ Error: {e}', ephemeral=True)
        return

    guild_id = interaction.guild.id
    gd = reaction_roles.setdefault(guild_id, {})

    key = str(msg_id)
    entry = gd.setdefault(key, {'channel_id': canal.id, 'pairs': []})

    for pair in entry['pairs']:
        if pair['emoji'] == emoji:
            await interaction.response.send_message(f'ℹ️ Ese emoji ya está configurado en ese mensaje.', ephemeral=True)
            return

    entry['pairs'].append({'emoji': emoji, 'role_id': rol.id})
    save_reaction_roles()

    try:
        await msg.add_reaction(emoji)
    except discord.HTTPException:
        pass

    await interaction.response.send_message(
        f'✅ Reacción {emoji} → {rol.mention} configurada en {canal.mention}.',
        ephemeral=True
    )


@bot.tree.command(name='reaccion-roles', description='Lista las configuraciones de roles por reacción')
async def reaccion_roles_list(interaction: discord.Interaction):
    if not await check_perms(interaction, 'manage_roles'):
        return

    guild_id = interaction.guild.id
    entries = reaction_roles.get(guild_id, {})

    if not entries:
        await interaction.response.send_message('ℹ️ No hay roles por reacción configurados.', ephemeral=True)
        return

    lines = []
    for key, entry in entries.items():
        chan = interaction.guild.get_channel(entry['channel_id'])
        chan_name = f'#{chan.name}' if chan else '?'
        for pair in entry['pairs']:
            role = interaction.guild.get_role(pair['role_id'])
            role_name = role.mention if role else '?'
            lines.append(f'`{key}` en {chan_name}: {pair["emoji"]} → {role_name}')

    MAX = 20
    text = '\n'.join(lines[:MAX])
    if len(lines) > MAX:
        text += f'\n... y {len(lines) - MAX} más'

    await interaction.response.send_message(f'```{text}```', ephemeral=True)


@bot.tree.command(name='reaccion-eliminar', description='Elimina una configuración de rol por reacción')
@app_commands.describe(mensaje_id='ID del mensaje', emoji='Emoji a eliminar (dejar vacío para eliminar todo el mensaje)')
async def reaccion_eliminar(interaction: discord.Interaction, mensaje_id: str, emoji: str = None):
    if not await check_perms(interaction, 'manage_roles'):
        return

    guild_id = interaction.guild.id
    entries = reaction_roles.get(guild_id, {})

    key = mensaje_id
    if key not in entries:
        await interaction.response.send_message('❌ No hay configuración para ese mensaje.', ephemeral=True)
        return

    if emoji:
        entry = entries[key]
        before = len(entry['pairs'])
        entry['pairs'] = [p for p in entry['pairs'] if p['emoji'] != emoji]
        removed = before - len(entry['pairs'])
        if removed == 0:
            await interaction.response.send_message('❌ Ese emoji no está configurado en ese mensaje.', ephemeral=True)
            return
        if not entry['pairs']:
            del entries[key]
        save_reaction_roles()
        await interaction.response.send_message(f'✅ {removed} configuración(es) eliminada(s).', ephemeral=True)
    else:
        del entries[key]
        save_reaction_roles()
        await interaction.response.send_message(f'✅ Configuración del mensaje `{mensaje_id}` eliminada.', ephemeral=True)


# ── Eventos: roles por reacción ─────────────────────────

@bot.event
async def on_raw_reaction_add(payload: discord.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return

    guild_id = payload.guild_id
    if not guild_id:
        return

    entries = reaction_roles.get(guild_id, {})
    key = str(payload.message_id)
    if key not in entries:
        return

    entry = entries[key]
    guild = bot.get_guild(guild_id)
    if not guild:
        return

    emoji_str = str(payload.emoji)
    for pair in entry['pairs']:
        if pair['emoji'] == emoji_str:
            role = guild.get_role(pair['role_id'])
            if not role:
                continue
            member = guild.get_member(payload.user_id)
            if not member:
                continue
            if role >= guild.me.top_role:
                continue
            try:
                await member.add_roles(role, reason='Rol por reacción')
            except Exception:
                pass
            break


@bot.event
async def on_raw_reaction_remove(payload: discord.RawReactionActionEvent):
    if payload.user_id == bot.user.id:
        return

    guild_id = payload.guild_id
    if not guild_id:
        return

    entries = reaction_roles.get(guild_id, {})
    key = str(payload.message_id)
    if key not in entries:
        return

    entry = entries[key]
    guild = bot.get_guild(guild_id)
    if not guild:
        return

    emoji_str = str(payload.emoji)
    for pair in entry['pairs']:
        if pair['emoji'] == emoji_str:
            role = guild.get_role(pair['role_id'])
            if not role:
                continue
            member = guild.get_member(payload.user_id)
            if not member:
                continue
            if role >= guild.me.top_role:
                continue
            try:
                await member.remove_roles(role, reason='Rol por reacción')
            except Exception:
                pass
            break


# ── Evento on_ready ──────────────────────────────────────

@bot.event
async def on_ready():
    print(f'{bot.user} ha iniciado sesión!')
    print(f'  ID: {bot.user.id}')
    print(f'  Servidores: {len(bot.guilds)}')
    print(f'  Anti-raid (creación): {RAID_THRESHOLD} canales en {RAID_WINDOW}s → ban')
    print(f'  Anti-nuke (borrado):  {RAID_THRESHOLD} canales en {RAID_WINDOW}s → ban')
    print(f'  Anti-media spam:      {MEDIA_THRESHOLD} canales distintos en {MEDIA_WINDOW}s → ban')
    print(f'  Anti-invite:          enlaces Discord → BAN + borrado')
    print(f'  Anti-keyword:         palabras peligrosas → BAN + borrado')
    print(f'  Anti-spam (texto):    {SPAM_THRESHOLD} mensajes en {SPAM_WINDOW}s → timeout {SPAM_MUTE_SECS}s + borrado')
    try:
        synced = await bot.tree.sync()
        print(f'  Comandos slash sincronizados: {len(synced)}')
    except Exception as e:
        print(f'  Error al sincronizar: {e}')
    total_entries = sum(len(entries) for entries in reaction_roles.values())
    print(f'  Reacción-roles:       {total_entries} mensajes configurados')


# ── Slash commands: webhooks ────────────────────────────

WEBHOOK_GROUP = app_commands.Group(
    name="webhook", description="Gestiona y envía webhooks personalizados"
)


@WEBHOOK_GROUP.command(name="send", description="Envía un mensaje por webhook con nombre, avatar y archivos")
@app_commands.describe(
    url="URL del webhook",
    contenido="Contenido del mensaje",
    nombre="Nombre personalizado (opcional)",
    avatar_url="URL del avatar personalizado (opcional)",
    archivo="Archivo a adjuntar (opcional)"
)
async def webhook_send(
    interaction: discord.Interaction,
    url: str,
    contenido: str,
    nombre: str = None,
    avatar_url: str = None,
    archivo: discord.Attachment = None
):
    if not await check_perms(interaction, 'manage_webhooks'):
        return

    await interaction.response.defer(ephemeral=True)

    try:
        webhook = discord.Webhook.from_url(url, client=bot)

        kwargs = {'content': contenido}
        if nombre:
            kwargs['username'] = nombre
        if avatar_url:
            kwargs['avatar_url'] = avatar_url
        if archivo:
            data = await archivo.read()
            kwargs['file'] = discord.File(BytesIO(data), filename=archivo.filename)

        await webhook.send(**kwargs)
        await interaction.followup.send('✅ Webhook enviado correctamente.', ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f'❌ Error al enviar webhook: {e}', ephemeral=True)


@WEBHOOK_GROUP.command(name="create", description="Crea un webhook en un canal")
@app_commands.describe(
    nombre="Nombre del webhook",
    canal="Canal donde crear el webhook (por defecto el actual)"
)
async def webhook_create(
    interaction: discord.Interaction,
    nombre: str,
    canal: discord.TextChannel = None
):
    if not await check_perms(interaction, 'manage_webhooks'):
        return

    canal = canal or interaction.channel

    try:
        webhook = await canal.create_webhook(name=nombre)
        await interaction.response.send_message(
            f'✅ Webhook creado en {canal.mention}\n'
            f'**URL:** `{webhook.url}`\n'
            f'**ID:** `{webhook.id}`',
            ephemeral=True
        )
    except Exception as e:
        await interaction.response.send_message(f'❌ Error al crear webhook: {e}', ephemeral=True)


@WEBHOOK_GROUP.command(name="list", description="Lista los webhooks del servidor")
async def webhook_list(interaction: discord.Interaction):
    if not await check_perms(interaction, 'manage_webhooks'):
        return

    await interaction.response.defer(ephemeral=True)

    try:
        webhooks = await interaction.guild.webhooks()
        if not webhooks:
            await interaction.followup.send('ℹ️ No hay webhooks en este servidor.', ephemeral=True)
            return

        lines = []
        for wh in webhooks:
            channel = f'#{wh.channel.name}' if wh.channel else '?'
            lines.append(f'• **{wh.name}** | {channel} | `{wh.id}`')

        text = '\n'.join(lines)
        if len(text) > 1900:
            text = text[:1900] + '...'

        await interaction.followup.send(f'**Webhooks ({len(webhooks)}):**\n{text}', ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f'❌ Error: {e}', ephemeral=True)


@WEBHOOK_GROUP.command(name="delete", description="Elimina un webhook por ID")
@app_commands.describe(webhook_id="ID del webhook a eliminar")
async def webhook_delete(interaction: discord.Interaction, webhook_id: str):
    if not await check_perms(interaction, 'manage_webhooks'):
        return

    await interaction.response.defer(ephemeral=True)

    try:
        wh_id = int(webhook_id)
        webhooks = await interaction.guild.webhooks()
        target = next((w for w in webhooks if w.id == wh_id), None)

        if not target:
            await interaction.followup.send('❌ Webhook no encontrado.', ephemeral=True)
            return

        channel_name = f'#{target.channel.name}' if target.channel else '?'
        await target.delete()
        await interaction.followup.send(f'✅ Webhook `{target.name}` eliminado de {channel_name}.', ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f'❌ Error: {e}', ephemeral=True)


bot.tree.add_command(WEBHOOK_GROUP)


# ── Entry point ──────────────────────────────────────────

if __name__ == '__main__':
    token = os.environ.get('DISCORD_TOKEN')
    if not token:
        token_path = os.path.join(os.path.dirname(__file__), 'token.txt')
        if os.path.exists(token_path):
            with open(token_path, 'r', encoding='utf-8') as f:
                token = f.read().strip()
    if not token:
        print('ERROR: No se encontró el token.')
        print('Crea "token.txt" con tu token o usa $env:DISCORD_TOKEN')
        exit(1)
    bot.run(token)
