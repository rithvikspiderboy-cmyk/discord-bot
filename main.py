import discord
from discord.ext import commands
from discord import app_commands
import random
import os
import asyncio
import time
from dotenv import load_dotenv
import re
from datetime import timedelta

# --- CONFIG & SETUP ---
load_dotenv()
token = os.getenv('DISCORD_TOKEN')

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='/', intents=intents)

# --- DATA STORAGE ---
players = {}
warns = {}
filter_enabled = True
protected_users = {}  # Tracks {user_id: expiration_timestamp}
bother_warns = {}     # Tracks protection warnings: {user_id: count}
uwu_users = set()


# --- USER RESTRICTIONS CONFIG ---
SUPREME_MASTER_ID = 1443611062489448529      # You — only person who can /give admin
ALLOWED_USER_IDS = {SUPREME_MASTER_ID}        # Dynamic admin list (grows via /give)



def is_authorized(interaction: discord.Interaction) -> bool:
    """Checks if the person running the slash command matches the allowed User IDs."""
    return interaction.user.id in ALLOWED_USER_IDS


async def deny_unauthorized(interaction: discord.Interaction):
    await interaction.response.send_message("❌ Unauthorized user.", ephemeral=True)


def get_player(user_id):
    if user_id not in players:
        players[user_id] = {
            "balance": 50000,
            "energy": 0,
            "charging": 0,
            "arrows": 0,
            "inventory": [],
            "t6_ready": False
        }
    return players[user_id]


# --- TRUTH OR DARE ---
truths = [
    "What's the most embarrassing thing that's ever happened to you?", "Have you ever had a crush on someone in this server?",
    "What's your biggest fear?", "What's the worst lie you've ever told?", "If you could kiss anyone in this server, who would it be?",
    "What's something you've never told anyone?", "Have you ever cheated on someone?", "What's your biggest insecurity?",
    "What's the most illegal thing you've ever done?", "Who do you think is the hottest person in the server?",
    "Have you ever stolen something?", "What's your body count?", "What's your guilty pleasure?",
    "Have you ever been caught doing something you shouldn't?", "What's the weirdest dream you've had?",
    "Who was your first crush?", "Have you ever lied to get out of trouble?", "What's your worst habit?",
    "If you could be invisible for a day, what would you do?", "Have you ever ghosted someone?",
    "What's the most childish thing you still do?", "Have you ever had a wardrobe malfunction?",
    "What's your most awkward moment with your crush?", "Have you ever been rejected?",
    "What's something you're ashamed of?", "Do you have a hidden talent?", "Have you ever broken someone's heart?",
    "What's the pettiest thing you've done?", "Have you ever faked being sick?", "What's your biggest regret?",
    "Have you ever had a near death experience?", "What's your weirdest fantasy?", "Do you talk to yourself?",
    "Have you ever been in love?", "What's the dumbest thing you've spent money on?", "Have you ever cried in public?",
    "What's your most toxic trait?", "Have you ever been friendzoned?", "What's something you judge people for?",
    "Have you ever lied in this server?", "What's the last lie you told?", "Do you have any secrets here?",
    "Have you ever had a situationship?", "What's your biggest turn off?", "Have you ever been catfished?",
    "What's the cringiest thing in your camera roll?", "Have you ever had a one night stand?", "Do you still sleep with a stuffed animal?",
    "What's your worst date story?", "Have you ever been dumped over text?"
]

dares = [
    "Send a voice message singing your favorite song badly.", "Post your most recent selfie in general.",
    "Change your nickname to something cringy for 10 minutes.", "DM the last person you messaged 'I love you'.",
    "Do 20 pushups and send proof.", "Roast the person to your right.", "Send a voice note barking like a dog.",
    "Reveal your last 5 searches.", "Let the next person who reacts control your next 3 messages.",
    "Change your status to something embarrassing for 1 hour.", "Call a random server member and say you miss them.",
    "Send your ex's name.", "Do your best impression of a celebrity in VC.", "Reveal your body count.",
    "Send your most embarrassing photo.", "Bark like a dog in voice chat.", "Moan someone's name in VC.",
    "Let someone control your next message.", "Post a voice message saying 'I'm a simp'.",
    "Dance in VC for 30 seconds.", "Show everyone your lockscreen.", "React with ❤️ to your last 10 messages."
]


class TruthOrDareView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Truth", style=discord.ButtonStyle.success, emoji="🟢")
    async def truth_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        question = random.choice(truths)
        embed = discord.Embed(title="🟢 Truth", description=question, color=0x00ff00)
        await interaction.response.send_message(embed=embed, view=TruthOrDareView())

    @discord.ui.button(label="Dare", style=discord.ButtonStyle.danger, emoji="🔴")
    async def dare_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        question = random.choice(dares)
        embed = discord.Embed(title="🔴 Dare", description=question, color=0xff0000)
        await interaction.response.send_message(embed=embed, view=TruthOrDareView())


# --- BOW GAME CLASS ---
class BowGame(discord.ui.View):
    def __init__(self, interaction: discord.Interaction, player_data):
        super().__init__(timeout=30)
        self.interaction = interaction
        self.p = player_data
        self.round = 1
        self.target = random.randint(1, 3)

    async def update_message(self, interaction, text):
        await interaction.response.edit_message(
            content=f"🎯 **Round {self.round}/5**\n🎯 **THE TARGET IS: {self.target}**\n\n{text}",
            view=self if self.round <= 5 else None
        )

    async def next_round(self, interaction):
        if self.round >= 5:
            self.p["balance"] += 40000
            inv_lower = [i.lower() for i in self.p["inventory"]]
            if "tier 5" not in inv_lower:
                self.p["inventory"].append("tier 5")
            return await interaction.response.edit_message(
                content="🎯 **U HAVE GRATE AIM!**\nReward: **40,000 coins** and **Tier 5** item added!", view=None)

        self.round += 1
        self.target = random.randint(1, 3)
        await self.update_message(interaction, "✅ **Nice shot! Keep going!**")

    @discord.ui.button(label="1", style=discord.ButtonStyle.primary)
    async def b1(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.target == 1:
            await self.next_round(interaction)
        else:
            await interaction.response.edit_message(content="❌ You missed!", view=None)

    @discord.ui.button(label="2", style=discord.ButtonStyle.primary)
    async def b2(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.target == 2:
            await self.next_round(interaction)
        else:
            await interaction.response.edit_message(content="❌ You missed!", view=None)

    @discord.ui.button(label="3", style=discord.ButtonStyle.primary)
    async def b3(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.target == 3:
            await self.next_round(interaction)
        else:
            await interaction.response.edit_message(content="❌ You missed!", view=None)


# --- EVENTS ---
@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"✅ Synced {len(synced)} slash command(s)")
    except Exception as e:
        print(f"❌ Sync failed: {e}")
    print(f'✅ Bot is online: Logged in as {bot.user.name}')


@bot.event
async def on_message(message):
    if message.author == bot.user:return
    # -------- Fake text commands (only for Master Sukuna) --------
    if message.author.id == 1443611062489448529:
        if message.content.lower() == "/hello":
            responses = [
                "Hello Master Sukuna, how are you?",
                "Welcome back, Master Sukuna.",
                "At your service, Master Sukuna.",
                "The King of Curses has arrived.",
                "How may I serve you today, Master Sukuna?"
            ]
            await message.channel.send(random.choice(responses))
            return
    # Sukuna name auto-reply (case-insensitive, ignores commands)
    # Name auto-replies (case-insensitive, ignores commands)
    # Name auto-replies (case-insensitive, ignores commands)
    if not message.content.startswith("/"):

        # Sukuna
        if re.search(r"\bsukuna\b", message.content, re.IGNORECASE):
            await message.channel.send("oh you mean master Sukuna, yeah he is the strongest")
            return

        # Xen
        if re.search(r"\bxen\b", message.content, re.IGNORECASE):
            await message.channel.send("oh you mean xen, yeah we love her")
            return

        if re.search(r"\bjune\b", message.content, re.IGNORECASE):
            await message.channel.send("oh you mean june, she is like the moon in the day")
            return

        # Sherry
        if re.search(r"\bsherry\b", message.content, re.IGNORECASE):
            await message.channel.send("oh sherry, she is Cringe sometimes (90:10) ")
            return

        #JVN3
        if re.search(r"\bayan\b", message.content, re.IGNORECASE):
            await message.channel.send("oh ayan, he made ts")
            return

        # Rui
        if re.search(r"\brui\b", message.content, re.IGNORECASE):
            await message.channel.send("oh you mean rui, yeah we love her")
            return

        # Ryan
        if re.search(r"\bryan\b", message.content, re.IGNORECASE):
            await message.channel.send("oh ryan? he is just a nice guy")
            return
        #ayan
        if re.search(r"\bayan2\b", message.content, re.IGNORECASE):
            await message.channel.send("oh ayan, he is sukuna's son")
            return
    # Protection system (still triggers on plain-text messages mentioning someone with "is bad")
    if "is bad" in message.content.lower():
        reporter_id = message.author.id
        if reporter_id in protected_users and time.time() < protected_users[reporter_id]:
            if message.mentions:
                botherer = message.mentions[0]
                if botherer.id != reporter_id and botherer.id != bot.user.id:
                    bother_warns[botherer.id] = bother_warns.get(botherer.id, 0) + 1
                    current_warns = bother_warns[botherer.id]

                    if current_warns >= 3:
                        try:
                            await message.channel.send(f"🚨 {botherer.mention} reached 3 warnings and has been kicked!")
                            await botherer.kick(reason="Bothering protected users.")
                            bother_warns[botherer.id] = 0
                        except Exception:
                            await message.channel.send(f"❌ I don't have permissions to kick {botherer.display_name}!")
                    else:
                        await message.channel.send(f"⚠️ {botherer.mention}, stop bothering {message.author.mention}! Warning **{current_warns}/3**.")
                    return

    # Bad word filter
    if filter_enabled:
        bad_words = ["shit", "fuck", "nigga", "bitch", "die", "basterd", "cunt", "faggot"]
        if any(word in message.content.lower() for word in bad_words):
            try:
                await message.delete()
            except:
                pass
            uid = message.author.id
            warns[uid] = warns.get(uid, 0) + 1
            return

    # UwU mode
    if message.author.id in uwu_users:
        original = message.content
        uwu_text = (
            original
            .replace("r", "w")
            .replace("l", "w")
            .replace("R", "W")
            .replace("L", "W")
        )
        try:
            await message.delete()
            await message.channel.send(f"**{message.author.display_name}:** {uwu_text} UwU")
        except:
            pass
        return

    await bot.process_commands(message)


# ====================== SLASH COMMANDS ======================

@bot.tree.command(name="mode", description="Turn the bad word filter ON or OFF.")
@app_commands.describe(status="on or off")
@app_commands.choices(status=[
    app_commands.Choice(name="on", value="on"),
    app_commands.Choice(name="off", value="off"),
])
async def mode(interaction: discord.Interaction, status: app_commands.Choice[str]):
    global filter_enabled
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)

    if status.value == "on":
        filter_enabled = True
        await interaction.response.send_message("🚨 **Bad word filter is now ON.** Safety first.")
    else:
        filter_enabled = False
        await interaction.response.send_message("🔓 **Bad word filter is now OFF.** No restrictions.")


@bot.tree.command(name="dismantle", description="Dismantle (kick) a member.")
@app_commands.describe(member="Who to dismantle")
async def dismantle(interaction: discord.Interaction, member: discord.Member):
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)
    if member == bot.user:
        return await interaction.response.send_message("🤖 You cannot kick the bot.")
    try:
        await interaction.response.send_message(f"⚔️ **Dismantled {member.mention}**")
        await member.kick(reason="Executed by the dismantle command.")
    except discord.Forbidden:
        await interaction.followup.send("❌ I don't have permission to kick this member.")

@bot.tree.command(name="shop", description="View the item shop.")
async def shop(interaction: discord.Interaction):
    embed = discord.Embed(title="🛒 The Item Shop", color=0xffcc00)
    embed.add_field(name="🪃 Boomerang", value="150k coins", inline=False)
    embed.add_field(name="🏹 Bow", value="100k coins", inline=False)
    embed.add_field(name="🔨 Hammer", value="75k coins", inline=False)
    embed.add_field(name="🔱 Lance", value="30k coins", inline=False)
    embed.add_field(name="📍 Arrows", value="5k coins", inline=False)
    embed.add_field(name="🐚 Sonar Shell", value="250 coins", inline=False)
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="buy", description="Buy an item from the shop.")
@app_commands.describe(item_name="The name of the item to buy")
async def buy(interaction: discord.Interaction, item_name: str):
    player_data = get_player(interaction.user.id)
    item_lower = item_name.lower().strip()
    shop_items = {
        "boomerang": 150000, "bow": 100000, "hammer": 75000, "lance": 30000,
        "arrow": 5000, "arrows": 5000, "sonar shell": 250
    }
    if item_lower not in shop_items:
        return await interaction.response.send_message("❌ Item not found in the shop. Use `/shop`.")

    cost = shop_items[item_lower]
    if player_data["balance"] < cost:
        return await interaction.response.send_message(
            f"❌ You do not have enough coins! You need **{cost:,}** coins.")

    player_data["balance"] -= cost
    if item_lower in ["arrow", "arrows"]:
        player_data["arrows"] += 1
        await interaction.response.send_message(
            f"🛒 Bought 1 Arrow for **{cost:,}** coins! Total arrows: {player_data['arrows']}")
    else:
        player_data["inventory"].append(item_name.title())
        await interaction.response.send_message(
            f"🛒 Successfully purchased a **{item_name.title()}** for **{cost:,}** coins!")


@bot.tree.command(name="bal", description="Check your or another user's balance.")
@app_commands.describe(member="(Optional) The member whose balance to check")
async def bal(interaction: discord.Interaction, member: discord.Member = None):
    target = member or interaction.user
    player_data = get_player(target.id)
    await interaction.response.send_message(
        f"💰 **{target.display_name}'s Balance:** {player_data['balance']:,} coins")


@bot.tree.command(name="addmoney", description="Add coins to a member's balance.")
@app_commands.describe(member="Who to give coins to", amount="How many coins to add")
async def addmoney(interaction: discord.Interaction, member: discord.Member, amount: int):
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)
    if amount <= 0:
        return await interaction.response.send_message("❌ Amount must be greater than 0.")
    player_data = get_player(member.id)
    player_data["balance"] += amount
    await interaction.response.send_message(
        f"✅ Added {amount:,} coins to {member.display_name}. Balance: {player_data['balance']:,} coins.")


@bot.tree.command(name="playbow", description="Play the bow archery mini-game.")
async def playbow(interaction: discord.Interaction):
    player_data = get_player(interaction.user.id)
    view = BowGame(interaction, player_data)
    await interaction.response.send_message(
        f"🎯 **Bow Game Started!**\n🎯 **THE TARGET IS: {view.target}**", view=view)


from typing import Union

@bot.tree.command(name="dm", description="Send a direct message to a server member.")
@app_commands.describe(member="Who to DM (must be in this server)", message="The message to send")
async def dm(
    interaction: discord.Interaction,
    member: discord.Member,
    message: str
):
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)

    if not message.strip():
        return await interaction.response.send_message(
            "❌ Message cannot be empty.", ephemeral=True
        )

    # Safety: stop the bot from trying to DM itself if you ever click yourself
    if member.id == bot.user.id:
        return await interaction.response.send_message(
            "❌ I cannot DM myself.", ephemeral=True
        )

    try:
        await member.send(message)
        await interaction.response.send_message(
            f"✅ DM sent to **{member.display_name}**.", ephemeral=True
        )
    except discord.Forbidden as e:
        print(f"[DM Forbidden] target={member.id} code={e.code} err={e}")
        if e.code == 50007:
            msg = (
                f"❌ Cannot DM **{member.display_name}**. Their DMs are locked "
                f"(or they blocked Uraume)."
            )
        elif e.code == 50278:
            msg = (
                f"❌ Cannot DM **{member.display_name}**: Uraume has no mutual "
                f"server with them (`50278`)."
            )
        else:
            msg = (
                f"❌ Discord blocked the DM to **{member.display_name}** "
                f"(error code `{e.code}`)."
            )
        await interaction.response.send_message(msg, ephemeral=True)
    except discord.HTTPException as e:
        print(f"[DM HTTPException] target={member.id} status={e.status} err={e}")
        await interaction.response.send_message(
            "❌ Failed to send DM due to a Discord API error.", ephemeral=True
        )


@bot.tree.command(name="protect", description="Protect a user from being bothered.")
@app_commands.describe(member="The member to protect", minutes="Duration in minutes (default 10)")
async def protect(interaction: discord.Interaction, member: discord.Member, minutes: int = 10):
    if interaction.user.id != 1443611062489448529:
        return await interaction.response.send_message(
            "❌ You do not have permission to use this command.", ephemeral=True)

    duration_seconds = minutes * 60
    expire_time = time.time() + duration_seconds
    protected_users[member.id] = expire_time
    bother_warns.clear()
    await interaction.response.send_message("of course, master Sukuna, whatever you say")
    await asyncio.sleep(duration_seconds)
    if member.id in protected_users and protected_users[member.id] == expire_time:
        del protected_users[member.id]


@bot.tree.command(name="hello_uraume", description="Greet Uraume.")
async def hello_uraume(interaction: discord.Interaction):
    if interaction.user.id == 1443611062489448529:
        boss_lines = [
            "hello, master sukuna",
            "hello, master sukuna, its a beautiful day",
            "hello, master sukuna, do you need anything"
        ]
        await interaction.response.send_message(random.choice(boss_lines))
    else:
        uraume_lines = [
            "is there anythng u need.",
            "if u need anything dm the co owner.",
        ]
        await interaction.response.send_message(random.choice(uraume_lines))


@bot.tree.command(name="uraume", description="Speak to Uraume.")
async def uraume(interaction: discord.Interaction):

    # Sukuna
    if interaction.user.id == 1443611062489448529:
        master_quotes = [
            "Yes, Master Sukuna.",
            "Is there anything you want me to do, Master Sukuna?",
            "At your service, Master Sukuna."
        ]
        await interaction.response.send_message(random.choice(master_quotes))

    # Your friend
    elif interaction.user.id == 1317244825199841292:
        await interaction.response.send_message(
            f"Its a pleasure, miss {interaction.user.mention}. Are you looking for Master Sukuna?"
        )

    # Everyone else
    else:
        bystander_quotes = [
            "do u need anything.",
            "hello.",
        ]
        await interaction.response.send_message(random.choice(bystander_quotes))


@bot.tree.command(name="truth", description="Get a random truth question.")
async def truth(interaction: discord.Interaction):
    embed = discord.Embed(title="🟢 Truth", description=random.choice(truths), color=0x00ff00)
    await interaction.response.send_message(embed=embed, view=TruthOrDareView())


@bot.tree.command(name="dare", description="Get a random dare.")
async def dare(interaction: discord.Interaction):
    embed = discord.Embed(title="🔴 Dare", description=random.choice(dares), color=0xff0000)
    await interaction.response.send_message(embed=embed, view=TruthOrDareView())


@bot.tree.command(name="uwu", description="Put a member into UwU mode.")
@app_commands.describe(member="The member to UwU-ify")
async def uwu(interaction: discord.Interaction, member: discord.Member):
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)
    uwu_users.add(member.id)
    await interaction.response.send_message(f"🩷 {member.mention} is now speaking UwU.")


@bot.tree.command(name="removeuwu", description="Remove UwU mode from a member.")
@app_commands.describe(member="The member to remove UwU mode from")
async def removeuwu(interaction: discord.Interaction, member: discord.Member):
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)
    uwu_users.discard(member.id)
    await interaction.response.send_message(f"✅ Removed UwU mode from {member.mention}.")


@bot.tree.command(name="nuke", description="Delete messages in the current channel")
@app_commands.describe(amount="How many messages to delete (1-1000)", reason="Reason for the nuke")
async def nuke(interaction: discord.Interaction, amount: int = 50, reason: str = None):
    if not is_authorized(interaction):
        return await interaction.response.send_message("❌ Unauthorized user.", ephemeral=True)

    if amount < 1 or amount > 1000:
        return await interaction.response.send_message(
            "❌ Amount must be between 1 and 1000.", ephemeral=True)

    await interaction.response.defer(ephemeral=True)

    try:
        deleted = await interaction.channel.purge(limit=amount)
        embed = discord.Embed(
            title="💥 Channel Nuked",
            description=f"Deleted **{len(deleted)}** messages.",
            color=0xff0000
        )
        if reason:
            embed.add_field(name="Reason", value=reason, inline=False)

        msg = await interaction.channel.send(embed=embed)
        await interaction.followup.send(f"✅ Deleted **{len(deleted)}** messages.", ephemeral=True)
        await asyncio.sleep(5)
        await msg.delete()

    except discord.Forbidden:
        await interaction.followup.send("❌ I need Manage Messages permission.", ephemeral=True)
    except Exception as e:
        await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

# ---------------- /cleave (timeout) ----------------
@bot.tree.command(name="cleave", description="Time out a member.")
@app_commands.describe(
    member="The member to time out",
    minutes="Duration in minutes (default 5, max 40320 = 28 days, Discord's hard limit)"
)
async def cleave(interaction: discord.Interaction, member: discord.Member, minutes: int = 5):
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)

    # Discord's hard cap on timeouts is 28 days = 40320 minutes
    MAX_MINUTES = 40320
    if minutes < 1:
        return await interaction.response.send_message("❌ Minutes must be at least 1.", ephemeral=True)
    if minutes > MAX_MINUTES:
        minutes = MAX_MINUTES
        capped_note = " *(capped at Discord's max: 28 days)*"
    else:
        capped_note = ""

    try:
        await member.timeout(timedelta(minutes=minutes), reason=f"Cleaved by {interaction.user}")
        await interaction.response.send_message(
            f"⚔️ **{member.mention} has been cleaved for {minutes} minute(s).**{capped_note}"
        )
    except discord.Forbidden:
        await interaction.response.send_message(
            "❌ I don't have permission to time out this member (need **Moderate Members** permission and a higher role).",
            ephemeral=True
        )
    except Exception as e:
        await interaction.response.send_message(f"❌ Error: {e}", ephemeral=True)

# ---------------- /domain (give role) ----------------
DOMAIN_ROLE_ID = 1520813130694000681

@bot.tree.command(name="domain", description="Grant a member the Domain role.")
@app_commands.describe(member="The member to give the Domain role to")
async def domain(interaction: discord.Interaction, member: discord.Member):
    if not is_authorized(interaction):
        return await deny_unauthorized(interaction)

    role = interaction.guild.get_role(DOMAIN_ROLE_ID)
    if role is None:
        return await interaction.response.send_message(
            f"❌ Could not find role with ID `{DOMAIN_ROLE_ID}`. Is it in this server?",
            ephemeral=True
        )

    if role in member.roles:
        return await interaction.response.send_message(
            f"ℹ️ {member.mention} already has **{role.name}**."
        )

    try:
        await member.add_roles(role, reason=f"Domain granted by {interaction.user}")
        await interaction.response.send_message(
            f"🌀 **Domain Expansion!** {member.mention} has been granted **{role.name}**."
        )
    except discord.Forbidden:
        await interaction.response.send_message(
            "❌ I don't have permission to assign that role (I need **Manage Roles** and my role must be above it).",
            ephemeral=True
        )
    except Exception as e:
        await interaction.response.send_message(f"❌ Error: {e}", ephemeral=True)

# ---------------- /give (grant admin access) ----------------
@bot.tree.command(name="give", description="Give a user access to all admin commands.")
@app_commands.describe(member="The user to grant admin access to")
async def give(interaction: discord.Interaction, member: discord.Member):
    if interaction.user.id != SUPREME_MASTER_ID:
        return await interaction.response.send_message(
            "❌ Only the Supreme Master can grant admin access.",
            ephemeral=True
        )

    if member.id in ALLOWED_USER_IDS:
        return await interaction.response.send_message(
            f"ℹ️ {member.mention} already has admin access.",
            ephemeral=True
        )

    ALLOWED_USER_IDS.add(member.id)
    await interaction.response.send_message(
        f"✅ {member.mention} has been granted admin access.",
        ephemeral=True
    )

# --- START THE BOT ---
if token:
    bot.run(token)
else:
    print("❌ Error: DISCORD_TOKEN is missing from your environment setup or .env file.")
