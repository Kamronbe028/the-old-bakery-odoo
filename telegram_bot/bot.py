"""@TheOldBakeryBot — B2B buyurtma boti (aiogram 3 + Odoo JSON-RPC).

Kafe/do'kon: ro'yxatdan o'tadi -> mahsulot va miqdor tanlaydi -> ertaga/indinga buyurtma beradi.
Buyurtma Odoo'da tasdiqlangan sotuv buyurtmasi bo'lib yaratiladi va kunlik ishlab chiqarish rejasiga
tushadi. "Tasdiqlandi" va "Yetkazildi" xabarlarini Odoo o'zi yuboradi (bakery_telegram moduli).

Sozlamalar old-bakery/.env faylidan o'qiladi:
    TELEGRAM_BOT_TOKEN, ODOO_URL, ODOO_DB, ODOO_USER, ODOO_PASSWORD
"""
import asyncio
import json
import logging
import os
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (BotCommand, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, Message,
                           ReplyKeyboardMarkup)


def load_env():
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


load_env()
TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
ODOO_URL = os.environ.get("ODOO_URL", "http://127.0.0.1:8069")
ODOO_DB = os.environ.get("ODOO_DB", "the_old_bakery")
ODOO_USER = os.environ.get("ODOO_USER", "admin")
ODOO_PASSWORD = os.environ["ODOO_PASSWORD"]

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("bakery_bot")


# ----------------------------------------------------------------------
# Odoo JSON-RPC
# ----------------------------------------------------------------------
class OdooError(Exception):
    pass


class Odoo:
    def __init__(self):
        self.uid = None

    def _rpc(self, service, method, *args):
        payload = {"jsonrpc": "2.0", "method": "call", "params": {"service": service, "method": method, "args": args}}
        req = urllib.request.Request(ODOO_URL + "/jsonrpc", json.dumps(payload).encode(),
                                     {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.load(resp)
        if data.get("error"):
            err = data["error"].get("data", {})
            raise OdooError(err.get("message") or data["error"].get("message"))
        return data["result"]

    def _call_sync(self, method, *args):
        if not self.uid:
            self.uid = self._rpc("common", "login", ODOO_DB, ODOO_USER, ODOO_PASSWORD)
            if not self.uid:
                raise OdooError("Odoo'ga ulanib bo'lmadi (login)")
        return self._rpc("object", "execute_kw", ODOO_DB, self.uid, ODOO_PASSWORD, "sale.order", method, list(args))

    async def call(self, method, *args):
        return await asyncio.to_thread(self._call_sync, method, *args)


odoo = Odoo()
router = Router()


class Order(StatesGroup):
    custom_qty = State()


def money(x):
    return f"{x:,.0f}".replace(",", " ") + " so'm"


MAIN_KB = ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
    [KeyboardButton(text="🛒 Yangi buyurtma"), KeyboardButton(text="📋 Buyurtmalarim")],
    [KeyboardButton(text="💰 Narxlar"), KeyboardButton(text="ℹ️ Yordam")],
])


def ikb(rows):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=t, callback_data=d) for t, d in row]
                                                 for row in rows])


# ----------------------------------------------------------------------
# Ro'yxatdan o'tish
# ----------------------------------------------------------------------
@router.message(CommandStart())
async def start(message: Message, state: FSMContext):
    await state.clear()
    me = await odoo.call("bakery_bot_me", str(message.chat.id))
    if me:
        await message.answer(f"Assalomu alaykum, <b>{me['name']}</b>! 🥖\n"
                             "The Old Bakery B2B botiga xush kelibsiz.\n"
                             "Ertangi buyurtma 18:00 gacha qabul qilinadi, yetkazish 07:30 gacha.",
                             reply_markup=MAIN_KB)
        return
    customers = await odoo.call("bakery_bot_customers")
    rows = [[(("✅ " if c["linked"] else "") + c["name"], f"link:{c['id']}")] for c in customers]
    await message.answer("🥖 <b>The Old Bakery</b> — kafe, restoran va do'konlar uchun buyurtma boti.\n\n"
                         "Kompaniyangizni tanlang:\n<i>(demo rejim: haqiqiy tizimda menejer tasdiqlaydi)</i>",
                         reply_markup=ikb(rows))


@router.callback_query(F.data.startswith("link:"))
async def link(cb: CallbackQuery):
    partner = await odoo.call("bakery_bot_link", str(cb.message.chat.id), int(cb.data.split(":")[1]),
                              cb.from_user.username or "")
    await cb.message.edit_text(f"✅ Siz <b>{partner['name']}</b> nomidan ulandingiz.")
    await cb.message.answer("Quyidagi menyudan foydalaning 👇", reply_markup=MAIN_KB)
    await cb.answer()


async def require_partner(message: Message):
    me = await odoo.call("bakery_bot_me", str(message.chat.id))
    if not me:
        await message.answer("Avval ro'yxatdan o'ting: /start")
    return me


# ----------------------------------------------------------------------
# Narxlar va buyurtmalar
# ----------------------------------------------------------------------
@router.message(F.text == "💰 Narxlar")
async def prices(message: Message):
    if not await require_partner(message):
        return
    cat = await odoo.call("bakery_bot_catalog", str(message.chat.id))
    lines = [f"• {i['name']} — <b>{money(i['price'])}</b>"
             + (f" <s>{money(i['list_price'])}</s>" if i["price"] < i["list_price"] else "") for i in cat["items"]]
    await message.answer(f"💰 <b>Sizning narxlaringiz</b> ({cat['pricelist']})\nQQS bilan, 1 dona uchun:\n\n"
                         + "\n".join(lines))


@router.message(F.text == "📋 Buyurtmalarim")
async def my_orders(message: Message):
    if not await require_partner(message):
        return
    orders = await odoo.call("bakery_bot_orders", str(message.chat.id), 5)
    if not orders:
        await message.answer("Hali buyurtma yo'q. 🛒 Yangi buyurtma bering!")
        return
    parts = []
    for o in orders:
        parts.append(f"<b>{o['name']}</b> · {o['date']} · {money(o['amount'])}\n{o['status']} {o['paid']}\n"
                     + "\n".join(f"   {l}" for l in o["lines"][:6]))
    await message.answer("📋 <b>Oxirgi buyurtmalar</b>\n\n" + "\n\n".join(parts))


@router.message(F.text == "ℹ️ Yordam")
@router.message(Command("help"))
async def help_(message: Message):
    await message.answer("ℹ️ <b>Qanday ishlaydi</b>\n"
                         "1. 🛒 Yangi buyurtma → mahsulot → miqdor\n"
                         "2. ✅ Rasmiylashtirish → ertaga yoki indinga\n"
                         "3. Buyurtma Odoo'da tasdiqlanadi va tungi smenada pishiriladi\n"
                         "4. Yetkazilganda bot xabar beradi 📦\n\n"
                         "☎️ +998 71 000 00 00")


# ----------------------------------------------------------------------
# Yangi buyurtma: savat
# ----------------------------------------------------------------------
async def catalog_keyboard(chat_id):
    cat = await odoo.call("bakery_bot_catalog", str(chat_id))
    btns = [(f"{i['name']} · {i['price']:,.0f}".replace(",", " "), f"p:{i['id']}") for i in cat["items"]]
    rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    return ikb(rows), {str(i["id"]): i for i in cat["items"]}


async def show_cart(target: Message, state: FSMContext, edit=False):
    data = await state.get_data()
    cart, items = data.get("cart", {}), data.get("items", {})
    if not cart:
        text = "🛒 Savat bo'sh. Mahsulot tanlang:"
        kb, items = await catalog_keyboard(target.chat.id)
        await state.update_data(items=items)
    else:
        total = sum(items[pid]["price"] * q for pid, q in cart.items())
        lines = [f"• {items[pid]['name']} × {q} = {money(items[pid]['price'] * q)}" for pid, q in cart.items()]
        text = "🛒 <b>Savat</b>\n" + "\n".join(lines) + f"\n\n<b>Jami: {money(total)}</b>"
        kb = ikb([[("➕ Yana qo'shish", "more"), ("🗑 Tozalash", "clear")], [("✅ Rasmiylashtirish", "checkout")]])
    if edit:
        await target.edit_text(text, reply_markup=kb)
    else:
        await target.answer(text, reply_markup=kb)


@router.message(F.text == "🛒 Yangi buyurtma")
async def new_order(message: Message, state: FSMContext):
    if not await require_partner(message):
        return
    await state.set_data({"cart": {}})
    kb, items = await catalog_keyboard(message.chat.id)
    await state.update_data(items=items)
    await message.answer("Qaysi mahsulotdan buyurtma berasiz? 👇", reply_markup=kb)


@router.callback_query(F.data == "more")
async def more(cb: CallbackQuery, state: FSMContext):
    kb, items = await catalog_keyboard(cb.message.chat.id)
    await state.update_data(items=items)
    await cb.message.edit_text("Yana qaysi mahsulot? 👇", reply_markup=kb)
    await cb.answer()


@router.callback_query(F.data.startswith("p:"))
async def pick_product(cb: CallbackQuery, state: FSMContext):
    pid = cb.data.split(":")[1]
    data = await state.get_data()
    item = data.get("items", {}).get(pid)
    if not item:
        await cb.answer("Katalog yangilandi, qaytadan tanlang", show_alert=True)
        return
    await state.update_data(current=pid)
    qtys = [10, 20, 30, 50, 100] if item["price"] < 50000 else [1, 2, 3, 5, 10]
    rows = [[(str(q), f"q:{q}") for q in qtys], [("✍️ Boshqa miqdor", "q:custom"), ("⬅️ Orqaga", "more")]]
    await cb.message.edit_text(f"<b>{item['name']}</b> — {money(item['price'])}\nNechta?", reply_markup=ikb(rows))
    await cb.answer()


async def add_to_cart(state: FSMContext, qty: int):
    data = await state.get_data()
    cart = data.get("cart", {})
    pid = data["current"]
    cart[pid] = cart.get(pid, 0) + qty
    await state.update_data(cart=cart, current=None)


@router.callback_query(F.data.startswith("q:"))
async def pick_qty(cb: CallbackQuery, state: FSMContext):
    value = cb.data.split(":")[1]
    if value == "custom":
        await state.set_state(Order.custom_qty)
        await cb.message.edit_text("Miqdorni raqam bilan yozing (masalan: 35):")
        await cb.answer()
        return
    await add_to_cart(state, int(value))
    await show_cart(cb.message, state, edit=True)
    await cb.answer("Savatga qo'shildi ✅")


@router.message(Order.custom_qty)
async def custom_qty(message: Message, state: FSMContext):
    if not message.text or not message.text.strip().isdigit() or not 0 < int(message.text) <= 2000:
        await message.answer("Iltimos, 1 dan 2000 gacha raqam yozing.")
        return
    await state.set_state(None)
    await add_to_cart(state, int(message.text))
    await show_cart(message, state)


@router.callback_query(F.data == "clear")
async def clear(cb: CallbackQuery, state: FSMContext):
    await state.update_data(cart={})
    await show_cart(cb.message, state, edit=True)
    await cb.answer("Savat tozalandi")


@router.callback_query(F.data == "checkout")
async def checkout(cb: CallbackQuery):
    d1, d2 = date.today() + timedelta(days=1), date.today() + timedelta(days=2)
    await cb.message.edit_reply_markup(reply_markup=ikb([
        [(f"📅 Ertaga ({d1:%d.%m})", "day:1"), (f"📅 Indinga ({d2:%d.%m})", "day:2")],
        [("⬅️ Savatga qaytish", "back_cart")],
    ]))
    await cb.answer("Yetkazish kunini tanlang")


@router.callback_query(F.data == "back_cart")
async def back_cart(cb: CallbackQuery, state: FSMContext):
    await show_cart(cb.message, state, edit=True)
    await cb.answer()


@router.callback_query(F.data.startswith("day:"))
async def place_order(cb: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    cart = data.get("cart", {})
    if not cart:
        await cb.answer("Savat bo'sh", show_alert=True)
        return
    lines = [{"product_id": int(pid), "qty": q} for pid, q in cart.items()]
    try:
        res = await odoo.call("bakery_bot_create_order", str(cb.message.chat.id), lines, int(cb.data.split(":")[1]))
    except OdooError as e:
        await cb.answer(str(e), show_alert=True)
        return
    await state.set_data({})
    await cb.message.edit_text(f"🧾 <b>{res['name']}</b> qabul qilindi!\n"
                               f"Yetkazish: <b>{res['delivery']}</b>, 07:30 gacha\n"
                               f"Summa: <b>{money(res['amount'])}</b>\n\n"
                               "Buyurtma kunlik ishlab chiqarish rejasiga tushdi 🔥")
    await cb.answer("Buyurtma yuborildi ✅")


@router.errors()
async def on_error(event):
    log.exception("Bot xatosi: %s", event.exception)
    upd = event.update
    target = upd.message or (upd.callback_query and upd.callback_query.message)
    if target:
        await target.answer("⚠️ Texnik xatolik. Birozdan keyin qayta urinib ko'ring.")
    return True


async def main():
    bot = Bot(TOKEN, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()
    dp.include_router(router)
    await bot.set_my_commands([BotCommand(command="start", description="Boshlash / menyu"),
                               BotCommand(command="help", description="Yordam")])
    log.info("Bot ishga tushdi, Odoo: %s / %s", ODOO_URL, ODOO_DB)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
