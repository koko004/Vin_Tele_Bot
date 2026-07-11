from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from telegram.error import RetryAfter
import db
import core
import asyncio
from logger import get_logger

# Get logger for this module
logger = get_logger(__name__)


async def hello(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        ver = db.get_parameter("version")
        await update.message.reply_text(
            f"Hello {update.effective_user.first_name}! Vinted-Notifications is running under version {ver}.\n"
        )
    except Exception as e:
        logger.error(f"Error in hello command: {str(e)}", exc_info=True)
        try:
            await update.message.reply_text(
                "An error occurred. Please try again later."
            )
        except Exception as e2:
            logger.error(f"Error sending error message: {str(e2)}")


class LeRobot:
    def __init__(self, queue):
        from telegram import Bot
        from telegram.ext import ApplicationBuilder, CommandHandler

        try:

            self.bot = Bot(db.get_parameter("telegram_token"))
            self.app = (
                ApplicationBuilder().token(db.get_parameter("telegram_token")).build()
            )

            # Create the item queue to send to telegram
            self.new_items_queue = queue

            # Handler verify if bot is running
            self.app.add_handler(CommandHandler("hello", hello))
            # Keyword handlers
            self.app.add_handler(CommandHandler("add_query", self.add_query))
            self.app.add_handler(CommandHandler("remove_query", self.remove_query))
            self.app.add_handler(CommandHandler("queries", self.queries))
            # Allowlist handlers
            self.app.add_handler(
                CommandHandler("clear_allowlist", self.clear_allowlist)
            )
            self.app.add_handler(CommandHandler("add_country", self.add_country))
            self.app.add_handler(CommandHandler("remove_country", self.remove_country))
            self.app.add_handler(CommandHandler("allowlist", self.allowlist))
            # Search handler
            self.app.add_handler(CommandHandler("search", self.search_now))

            # TODO : Help command

            # TODO : Manage removals after current items have been processed.

            job_queue = self.app.job_queue
            # Set the commands
            job_queue.run_once(self.set_commands, when=1)
            # Every day we check for a new version
            job_queue.run_repeating(self.check_version, interval=86400, first=1)
            # Every second we check for new posts to send to telegram
            job_queue.run_once(self.check_telegram_queue, when=1)

            self.app.run_polling()
        except Exception as e:
            logger.error(f"Error initializing bot: {str(e)}", exc_info=True)

    ### QUERIES ###

    # Add a query to the db
    async def add_query(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        try:
            query = context.args
            if not query:
                await update.message.reply_text("No query provided.")
                return

            # Split the message into name=query if it contains an equal sign before the url. Store them separately
            if "=http" in query[0]:
                name, url = query[0].split("=", 1)
            else:
                name = None
                url = query[0]
            # Process the query using the core function
            message, is_new_query = core.process_query(url, name)

            if is_new_query:
                # Create a string with all the keywords
                query_list = core.get_formatted_query_list()
                await update.message.reply_text(
                    f"{message} \nCurrent queries: \n{query_list}"
                )
            else:
                await update.message.reply_text(message)
        except Exception as e:
            logger.error(f"Error adding query: {str(e)}", exc_info=True)
            try:
                await update.message.reply_text(
                    "An error occurred while adding the query. Please try again later."
                )
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    # Remove a query from the db
    async def remove_query(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        try:
            number = context.args
            if not number:
                await update.message.reply_text("No number provided.")
                return

            # Process the removal using the core function
            if number[0] != "all":
                number[0] = db.get_query_id_by_rowid(number[0])
            message, success = core.process_remove_query(str(number[0]))

            if success:
                if number[0] == "all":
                    await update.message.reply_text(message)
                else:
                    # Get the updated list of queries
                    query_list = core.get_formatted_query_list()
                    await update.message.reply_text(
                        f"{message} \nCurrent queries: \n{query_list}"
                    )
            else:
                await update.message.reply_text(message)
        except Exception as e:
            logger.error(f"Error removing query: {str(e)}", exc_info=True)
            try:
                await update.message.reply_text(
                    "An error occurred while removing the query. Please try again later."
                )
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    # get all queries from the db
    async def queries(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            query_list = core.get_formatted_query_list()
            await update.message.reply_text(f"Current queries: \n{query_list}")
        except Exception as e:
            logger.error(f"Error retrieving queries: {str(e)}", exc_info=True)
            try:
                await update.message.reply_text(
                    "An error occurred while retrieving the queries. Please try again later."
                )
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    ### ALLOWLIST ###

    async def clear_allowlist(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        try:
            db.clear_allowlist()
            await update.message.reply_text(
                "Allowlist cleared. All countries are allowed."
            )
        except Exception as e:
            logger.error(f"Error clearing allowlist: {str(e)}", exc_info=True)
            try:
                await update.message.reply_text(
                    "An error occurred while clearing the allowlist. Please try again later."
                )
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    async def add_country(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        try:
            country = context.args
            if not country:
                await update.message.reply_text("No country provided")
                return

            # Process the country using the core function
            message, country_list = core.process_add_country(" ".join(country))

            await update.message.reply_text(
                f"{message} Current allowlist: {country_list}"
            )
        except Exception as e:
            logger.error(f"Error adding country to allowlist: {str(e)}", exc_info=True)
            try:
                await update.message.reply_text(
                    "An error occurred while adding the country to the allowlist. Please try again later."
                )
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    async def remove_country(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        try:
            country = context.args
            if not country:
                await update.message.reply_text("No country provided")
                return

            # Process the country using the core function
            message, country_list = core.process_remove_country(" ".join(country))

            await update.message.reply_text(
                f"{message} Current allowlist: {country_list}"
            )
        except Exception as e:
            logger.error(
                f"Error removing country from allowlist: {str(e)}", exc_info=True
            )
            try:
                await update.message.reply_text(
                    "An error occurred while removing the country from the allowlist. Please try again later."
                )
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    async def allowlist(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        try:
            if db.get_allowlist() == 0:
                await update.message.reply_text(
                    "No allowlist set. All countries are allowed."
                )
            else:
                await update.message.reply_text(
                    f"Current allowlist: {db.get_allowlist()}"
                )
        except Exception as e:
            logger.error(f"Error retrieving allowlist: {str(e)}", exc_info=True)
            try:
                await update.message.reply_text(
                    "An error occurred while retrieving the allowlist. Please try again later."
                )
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    ### TELEGRAM SPECIFIC FUNCTIONS ###

    async def search_now(
        self, update: Update, context: ContextTypes.DEFAULT_TYPE
    ) -> None:
        """Trigger an immediate search and send results to Telegram."""
        try:
            await update.message.reply_text("🔍 Searching for items... Please wait.")

            from pyVintedVN import Vinted

            all_queries = db.get_queries()
            if not all_queries:
                await update.message.reply_text("No queries configured. Add a query first.")
                return

            vinted = Vinted()
            items_per_query = int(db.get_parameter("items_per_query"))
            show_old_articles = db.get_parameter("show_old_articles") == "True"
            new_item_minutes_str = db.get_parameter("new_item_minutes")
            new_item_minutes = int(new_item_minutes_str) if new_item_minutes_str else 20

            total_sent = 0
            for query in all_queries:
                try:
                    all_items = vinted.items.search(query[1], nbr_items=items_per_query)
                    if show_old_articles:
                        data = all_items
                    else:
                        data = [item for item in all_items if item.is_new_item(minutes=new_item_minutes)]

                    for item in data[:10]:  # Limit to 10 per query to avoid spam
                        message_template = db.get_parameter("message_template")
                        content = message_template.format(
                            title=item.title,
                            price=str(item.price) + " " + item.currency,
                            brand=item.brand_title,
                            image=None if item.photo is None else item.photo,
                        )
                        await self.send_new_post(content, item.url, "Open Vinted")
                        total_sent += 1
                        await asyncio.sleep(0.5)  # Small delay between messages

                except Exception as e:
                    logger.error(f"Error searching query {query[1]}: {str(e)}", exc_info=True)

            if total_sent == 0:
                await update.message.reply_text("No items found matching your criteria.")
            else:
                await update.message.reply_text(f"✅ Search complete! Found {total_sent} items.")

        except Exception as e:
            logger.error(f"Error in search_now: {str(e)}", exc_info=True)
            try:
                await update.message.reply_text("An error occurred while searching.")
            except Exception as e2:
                logger.error(f"Error sending error message: {str(e2)}")

    async def send_new_post(self, content, url, text, buy_url=None, buy_text=None):
        try:
            async with self.bot:
                chat_ID = str(db.get_parameter("telegram_chat_id"))
                buttons = [[InlineKeyboardButton(text=text, url=url)]]
                if buy_url and buy_text:
                    buttons.append([InlineKeyboardButton(text=buy_text, url=buy_url)])
                await self.bot.send_message(
                    chat_ID,
                    content,
                    parse_mode="HTML",
                    read_timeout=40,
                    write_timeout=40,
                    reply_markup=InlineKeyboardMarkup(buttons),
                )
        except RetryAfter as e:
            retry_after = e.retry_after
            logger.error(
                f"Flood control exceeded. Retrying in {retry_after + 2} seconds"
            )
            await asyncio.sleep(retry_after + 2)
            # Retry sending the message
            await self.send_new_post(content, url, text, buy_url, buy_text)
        except Exception as e:
            logger.error(f"Error sending new post: {str(e)}", exc_info=True)

    async def check_version(self, context: ContextTypes.DEFAULT_TYPE):
        try:
            # get latest version from the repository
            should_update, VER, latest_version, url = core.check_version()

            if not should_update:
                await self.send_new_post(
                    f"Version {latest_version} is now available. Please update the bot.",
                    url,
                    "Open Github",
                )
        except Exception as e:
            logger.error(f"Error checking for new version: {str(e)}", exc_info=True)

    async def check_telegram_queue(self, context: ContextTypes.DEFAULT_TYPE):
        try:
            while 1:
                if not self.new_items_queue.empty():
                    content, url, text, buy_url, buy_text = self.new_items_queue.get()
                    await self.send_new_post(content, url, text, buy_url, buy_text)
                else:
                    await asyncio.sleep(0.1)
                    pass
        except Exception as e:
            logger.error(f"Error checking telegram queue: {str(e)}", exc_info=True)

    async def set_commands(self, context: ContextTypes.DEFAULT_TYPE):
        try:
            await self.bot.set_my_commands(
                [
                    ("hello", "Verify if bot is running"),
                    ("add_query", "Add a keyword to the bot"),
                    ("remove_query", "Remove a keyword from the bot"),
                    ("queries", "List all queries"),
                    ("search", "Search for items now"),
                    ("clear_allowlist", "Clear the allowlist"),
                    ("add_country", "Add a country to the allowlist"),
                    ("remove_country", "Remove a country from the allowlist"),
                    ("allowlist", "List all countries in the allowlist"),
                ]
            )
            logger.info("Bot commands set successfully")
        except Exception as e:
            logger.error(f"Error setting bot commands: {str(e)}", exc_info=True)
