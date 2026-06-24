# Discord Font Bot — Cambiador de Canales

Bot de Discord que renombra **todos los canales** de un servidor aplicando
distintos estilos de letra, limpiando separadores, y añadiendo prefijos
como `🔐︱` o `👑︱`.

---

## Requisitos

- Python 3.10+
- pip (gestor de paquetes)

## Instalación

```powershell
cd ruta/al/discord-font-bot
pip install -r requirements.txt
```

## Token

Crea un archivo `token.txt` en la carpeta con el token del bot:

```
MTUxNjIxNjM0Njk4MjIxOTkxNg.XXXXXXXXXX.XXXXXXXXXX
```

O usa variable de entorno:

```powershell
$env:DISCORD_TOKEN="tu_token"
```

## Ejecutar

```powershell
python bot.py
```

---

## Comandos (Slash Commands)

### `/convertir`
Convierte todos los canales a **small caps** y limpia separadores.
```
〘🛠️〙𝘼𝙔𝙐𝘿𝘼𝙉𝙏𝙀 𝘿𝙀 𝙋𝙍𝙊𝙂𝙍𝘼𝙈𝘼𝘾𝙄𝙊𝙉
  → 🛠️ᴀʏᴜᴅᴀɴᴛᴇ ᴅᴇ ᴘʀᴏɢʀᴀᴍᴀᴄɪᴏɴ
```

### `/limpiar`
Elimina **brackets, barras `︱`, separadores `ーーー` `━━━`**.
Solo deja: **emojis + letras + números**.
```
📚︱ɴᴏʀᴍᴀᴛɪᴠᴀꜱーーー
  → 📚normativas
```

### `/estilo <estilo> [prefijo]`
Cambia todos los canales al estilo elegido, conservando el prefijo `👑︱`.
- `prefijo: True` → añade `🔐︱` a canales sin emoji ni brackets
```
general-chat → 🔐︱ɢᴇɴᴇʀᴀʟᴄʜᴀᴛ  (smallcaps + prefijo)
```

### `/renombrar <estilo> [prefijo]`
Todo en uno: **limpia** → **prefijo** → **estilo**.
Por defecto `prefijo: True`.

### `/prefijar`
Añade `🔐︱` solo a canales que **no tengan** emoji ni brackets.
```
normativas     → 🔐︱normativas
📚normativas   → 📚normativas  (ya tiene emoji, se salta)
```

### `/preview [estilo] [prefijo]`
Previsualiza cómo quedarían los cambios sin aplicarlos.

### `/texto <texto> [estilo]`
Prueba un texto con cualquier estilo.

### `/purge <cantidad>`
Borra mensajes del canal actual (1-100). Requiere permiso "Gestionar mensajes".

---

## Estilos de letra disponibles

| Comando         | Vista previa              |
|-----------------|---------------------------|
| `smallcaps`     | ᴀʏᴜᴅᴀ (Small Caps)       |
| `bold`          | 𝐀𝐲𝐮𝐝𝐚 (Bold)             |
| `italic`        | 𝐴𝑦𝑢𝑑𝑎 (Italic)           |
| `bold_italic`   | 𝑨𝒚𝒖𝒅𝒂 (Bold Italic)     |
| `sans`          | 𝖠𝗒𝗎𝖽𝖺 (Sans)             |
| `sans_bold`     | 𝗔𝘆𝘂𝗱𝗮 (Sans Bold)        |
| `sans_italic`   | 𝘈𝘺𝘶𝘥𝘢 (Sans Italic)      |
| `sans_bold_italic` | 𝘼𝙮𝙪𝙙𝙖 (Sans Bold Italic) |
| `mono`          | 𝙰𝚢𝚞𝚍𝚊 (Monospace)        |
| `doublestruck`  | 𝔸𝕪𝕦𝕕𝕒 (Double Struck)    |
| `fraktur`       | 𝔄𝔶𝔲𝔡𝔞 (Fraktur)          |
| `script`        | 𝒜𝓎𝓊𝒹𝒶 (Script)           |
| `fullwidth`     | Ａｙｕｄａ (Fullwidth)      |

---

## Comportamiento detallado

### Prefijo `emoji + ︱`
Cuando un canal empieza con `[emoji]︱` (ej: `👑︱`, `📚︱`, `🔐︱`),
**el prefijo se conserva** al aplicar cualquier estilo.
Solo se cambia la parte del texto después del prefijo.

```
👑︱ ᴏᴡɴᴇʀꜱ  →  👑︱ 𝗼𝘄𝗻𝗲𝗿𝘀  (sans_bold)
📚︱normativas  →  📚︱ɴᴏʀᴍᴀᴛɪᴠᴀꜱ  (smallcaps)
```

### Limpieza de nombres (`clean_channel_name`)
Elimina todo lo que **no** sea:
- Emojis (`📚`, `👑`, `🛠️`, etc.)
- Letras (incluyendo acentos y otros alfabetos)
- Números (`0-9`)
- Espacios

Elimina específicamente:
- Brackets: `〘〙【】〖〗「」[](){}`
- Barras: `︱│❘|`
- Separadores: `ー━━─—–－＝➖〰～~·•_`
- También `︱` suelto (no forma parte de prefijo `emoji+︱`)
- Espaços múltiples se colapsan en uno

### Recuperación de números viejos
Si canales tienen caracteres de versión anterior del bot
(como `ᵒᵐ²³ᵏ` en lugar de `01234`), se recuperan automáticamente
a dígitos normales al ejecutar cualquier comando.

### Permisos necesarios
- **Gestionar canales** — para renombrar canales
- **Gestionar mensajes** — para `/purge`
- **Leer mensajes / Ver canales** — para listar canales

---

## Estructura del proyecto

```
discord-font-bot/
├── bot.py          # Bot principal con todos los comandos
├── converter.py    # Lógica de conversión de fuentes y limpieza
├── requirements.txt
├── token.txt       # (creado por el usuario)
└── README.md
```

---

## Notas para desarrollo futuro

- `converter.py` exporta `STYLE_META` (lista de tuplas) para crear
  los choices de los comandos slash
- Para añadir un nuevo estilo: crear el dict de mapeo, llamar
  `_build_style('nombre', dict)`, y añadir a `STYLE_META`
- `_is_emoji(ch)` detecta emojis por rango Unicode
- `split_emoji_prefix(text)` devuelve `(prefijo, cuerpo)`
  para preservar el patrón `[emoji]︱`
