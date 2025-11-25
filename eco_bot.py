import os
import discord
from discord.ext import commands
from datetime import datetime, timedelta
import pytz
from dateutil import parser

# -------------- CONFIG --------------

# Put your real bot token here, in quotes:
TOKEN = os.getenv("DISCORD_TOKEN")
if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN environment variable is not set!")


# Linkshell Eco-Warrior rotation order
ROTATION = ["Windurst", "San d'Oria", "Bastok"]

# Local timezone for display (your time)
TZ = pytz.timezone("America/New_York")

# Weekly reset is at a fixed UTC time:
# 15:00 UTC on Sunday  = 10:00 EST / 11:00 EDT
RESET_UTC_HOUR = 15

# FIRST RESET in your schedule, as a UTC datetime
# This is the Sunday reset that starts your rotation (Windurst)
FIRST_RESET_UTC = datetime(2025, 11, 23, RESET_UTC_HOUR, 0, 0, tzinfo=pytz.utc)


# -------------- HELPER FUNCTIONS --------------

def get_reset_for_datetime(dt: datetime) -> datetime:
    """
    Given any datetime dt, return the most recent ECO reset at or before dt.
    Reset is Sunday at RESET_UTC_HOUR (UTC).
    """
    # Work in UTC for reset logic so DST is handled cleanly
    dt_utc = dt.astimezone(pytz.utc)

    # Monday = 0, Sunday = 6  -> days since Sunday
    days_since_sunday = (dt_utc.weekday() + 1) % 7
    last_sunday = dt_utc - timedelta(days=days_since_sunday)

    # Set time on that Sunday to the fixed reset hour in UTC
    reset_utc = last_sunday.replace(
        hour=RESET_UTC_HOUR, minute=0, second=0, microsecond=0
    )

    # If we haven't hit this week's reset yet, go back one week
    if reset_utc > dt_utc:
        reset_utc -= timedelta(days=7)

    # Return reset time in local timezone for display
    return reset_utc.astimezone(TZ)


def get_rotation_index_for_reset(reset_local: datetime) -> int:
    """
    Given a reset datetime (in local tz), figure out which nation it is
    by counting weeks since FIRST_RESET_UTC.
    """
    # Convert this reset back to UTC to compare with FIRST_RESET_UTC
    reset_utc = reset_local.astimezone(pytz.utc)

    # Compare dates (both are Sundays at the same UTC hour)
    delta_days = (reset_utc.date() - FIRST_RESET_UTC.date()).days
    weeks = delta_days // 7
    index = weeks % len(ROTATION)
    return index


def nation_for_datetime(dt: datetime):
    """
    Return (nation, reset_local) for the weekly cycle that dt falls into.
    """
    reset_local = get_reset_for_datetime(dt)
    idx = get_rotation_index_for_reset(reset_local)
    nation = ROTATION[idx]
    return nation, reset_local


def nation_for_specific_date(date_str: str):
    """
    Nation for the reset that covers the given local calendar date (YYYY-MM-DD).
    We treat the given date as local noon and see which weekly cycle that falls in.
    """
    # Parse date string to a date
    dt_parsed = parser.parse(date_str)
    # Local noon on that date
    dt_local_noon = TZ.localize(datetime(dt_parsed.year, dt_parsed.month, dt_parsed.day, 12, 0, 0))
    return nation_for_datetime(dt_local_noon)


# -------------- DISCORD BOT SETUP --------------

intents = discord.Intents.default()
intents.message_content = True  # allow the bot to see message text like !eco
bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} (ID: {bot.user.id})")
    print("Eco Warrior bot is online!")


@bot.command(name="eco")
async def eco_cmd(ctx, arg: str = None, date_str: str = None):
    """
    !eco                -> this week's nation
    !eco next           -> next week's nation
    !eco date YYYY-MM-DD -> nation for that date's week
    """
    now_local = datetime.now(TZ)

    # Just "!eco"
    if arg is None:
        nation, reset = nation_for_datetime(now_local)
        await ctx.send(
            f"Week of: **{reset.strftime('%A, %B %d')}**\n"
            f"Assigned Nation: **{nation}**"
        )
        return

    # "!eco next"
    if arg.lower() == "next":
        this_reset = get_reset_for_datetime(now_local)
        # Add 7 days to get next week's reset
        next_reset_local = this_reset + timedelta(days=7)
        idx = get_rotation_index_for_reset(next_reset_local)
        nation = ROTATION[idx]
        await ctx.send(
            f"**Next Eco-Warrior Cycle**\n"
            f"Reset: **{next_reset_local.strftime('%A, %B %d')}**\n"
            f"Assigned Nation: **{nation}**"
        )
        return

    # "!eco date YYYY-MM-DD"
    if arg.lower() == "date" and date_str is not None:
        try:
            nation, reset = nation_for_specific_date(date_str)
            await ctx.send(
                f"📅 **Eco-Warrior for {date_str}**\n"
                f"Reset for that week: **{reset.strftime('%A, %B %d')} {TZ.zone}**\n"
                f"Assigned Nation: **{nation}**"
            )
        except Exception as e:
            await ctx.send(
                f"❌ Couldn't parse that date. Use `YYYY-MM-DD`.\n"
                f"Error: `{e}`"
            )
        return

    # Fallback/help text
    await ctx.send(
        "Usage:\n"
        "`!eco` → this week's nation\n"
        "`!eco next` → next week's nation\n"
        "`!eco date YYYY-MM-DD` → nation on that date"
    )


bot.run(TOKEN)
