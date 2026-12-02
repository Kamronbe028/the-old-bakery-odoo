# The Old Bakery: Odoo 19 Community loyihasi

Non mahsulotlari ishlab chiqaruvchi "The Old Bakery" kompaniyasi uchun Odoo 19 Community asosidagi ERP loyiha:
biznes g'oyadan boshlab ishlab chiqarish, savdo, B2B Telegram buyurtmalar va rahbar paneligacha.

## Modullar (`custom_addons/`)
| Modul | Nima qiladi |
|---|---|
| `bakery_process_atlas` | **Jarayonlar atlasi**: Business Model Canvas, g'oyadan ochilishgacha yo'l, qiymat zanjiri, 8 ta swimlane diagramma (P2P, Plan-to-Produce, O2C, Lead, POS, Waste, H2R, R2R). Har qadam jonli Odoo ma'lumotiga ulangan. Rollar matritsasi, lug'at, g'oyalar banki |
| `bakery_production` | **Kunlik reja** (B2B + 4 haftalik POS prognozi + zaxira − qoldiq − rejadagi MO) → MO va RFQ, **tannarx tahlili**, **narx simulyatori**, **partiya yorlig'i** (70×50 mm, QR-kod, yaroqlilik muddati). Har kuni 20:00 da ertangi reja avtomatik |
| `bakery_dashboard` | **Rahbar paneli**: bugungi va 30 kunlik tushum, B2B/do'kon trendi, top mahsulotlar, chiqindi %, yalpi marja, qarzdorlar |
| `bakery_website` | **Brendlangan sayt**: logotip, ranglar, bosh sahifa, mahsulot rasmlari, sarlavha/futer, B2B bo'limi |
| `bakery_telegram` | **B2B Telegram buyurtmalar**: bot API, mijozning narxlar ro'yxati, "tasdiqlandi"/"yetkazildi" xabarlari |
| `home_theme` | Home Screen Theme (SynthraTech, LGPL-3, apps.odoo.com), jigarrang palitra |

## Telegram bot (`telegram_bot/`)
[@TheOldBakeryBot](https://t.me/TheOldBakeryBot): kafe ro'yxatdan o'tadi → mahsulot va miqdor → ertaga/indinga →
Odoo'da tasdiqlangan sotuv buyurtmasi → kunlik ishlab chiqarish rejasiga tushadi.
```powershell
powershell -ExecutionPolicy Bypass -File telegram_bot\run_bot.ps1
```
Sozlamalar `old-bakery/.env` faylida (git'ga kirmaydi): `TELEGRAM_BOT_TOKEN`, `ODOO_URL`, `ODOO_DB`, `ODOO_USER`, `ODOO_PASSWORD`.
Odoo tomoni token'ni `bakery_telegram.bot_token` tizim parametridan oladi.

## Ma'lumot va rasm skriptlari (`scripts/`)
Odoo shell orqali (`odoo-bin shell -c odoo.conf -d the_old_bakery --no-http < skript.py`):
1. `seed_master.py`: mahsulotlar, retseptlar, ish markazlari, hamkorlar, xodimlar, POS
2. `seed_history.py`: 30 kunlik tarix (`BAKERY_DRY_RUN=1`, `BAKERY_DAYS=3`, `BAKERY_ONLY_TODAY=1`)
3. `tune_costs.py`: realistik ish markazi xarajatlari va sotuv narxlari (marja 22–51%)
4. `setup_theme.py`: backend mavzu ranglari va fon

Rasmlar (Pillow): `make_brand_images.py` (logotip, banner), `make_product_images.py` (12 mahsulot), `make_icon.py`, `make_dashboard_icon.py`.

## Muhit
- Odoo 19.0 Community (Windows xizmati `odoo-server-19.0`), PostgreSQL 16, http://localhost:8069
- Baza: `the_old_bakery`, kompaniya: The Old Bakery (UZ, so'm, QQS 12% narx ichida)
- Ilovalar: Manufacturing, Inventory, Purchase, Sales, Point of Sale, Invoicing, CRM, Employees, Website/eCommerce, l10n_uz

## Xizmat bilan ishlash
- `custom_addons`ni Odoo xizmatiga ulash (bir marta): `scripts\connect_service.ps1`
- Python kodi o'zgargach xizmatni qayta ishga tushirish: `scripts\restart_odoo.ps1`
- Modulni yangilash:
```powershell
& "C:\Program Files\Odoo 19.0.20260910\python\python.exe" "C:\Program Files\Odoo 19.0.20260910\server\odoo-bin" -c "C:\Program Files\Odoo 19.0.20260910\server\odoo.conf" -d the_old_bakery -u bakery_production --stop-after-init
```
