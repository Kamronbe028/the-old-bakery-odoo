# The Old Bakery: Odoo 19 Community loyihasi

Non mahsulotlari ishlab chiqaruvchi "The Old Bakery" kompaniyasi uchun Odoo 19 Community asosidagi ERP loyiha.

## Tarkib
| Papka | Nima |
|---|---|
| `custom_addons/bakery_process_atlas` | **Jarayonlar atlasi** moduli: biznes g'oya (Business Model Canvas), g'oyadan ochilishgacha bo'lgan yo'l, qiymat zanjiri, swimlane jarayon diagrammalari (P2P, Plan-to-Produce, O2C, Lead, POS, Waste, H2R, R2R), rollar matritsasi, lug'at, g'oyalar banki |
| `scripts/` | Odoo bilan JSON-RPC orqali ishlash skriptlari |

| `custom_addons/bakery_production` | **Kunlik reja** (B2B + 4 haftalik do'kon prognozi + zaxira − qoldiq − rejadagi MO), xomashyo kerakliligi → RFQ, **tannarx tahlili** (BoM xomashyo + ish markazi vaqti), **narx simulyatori**. Har kuni 20:00 da ertangi reja avtomatik. Menyu: Manufacturing → Novvoyxona |
| `custom_addons/home_theme` | Home Screen Theme (SynthraTech, LGPL-3, apps.odoo.com dan), jigarrang ranglar `scripts/setup_theme.py` |

## Ma'lumot skriptlari (`odoo-bin shell ... < skript.py`)
1. `seed_master.py`: mahsulotlar, retseptlar, ish markazlari, hamkorlar, xodimlar, POS
2. `seed_history.py`: 30 kunlik tarix (`BAKERY_DRY_RUN=1`, `BAKERY_DAYS=3`, `BAKERY_ONLY_TODAY=1`)
3. `tune_costs.py`: realistik ish markazi xarajatlari va sotuv narxlari (marja 22–51%)
4. `setup_theme.py`: mavzu ranglari va fon rasmi

## Muhit
- Odoo 19.0 Community (Windows xizmati `odoo-server-19.0`), PostgreSQL 16
- Baza: `the_old_bakery`, kompaniya: The Old Bakery (UZ, UZS)
- O'rnatilgan ilovalar: Manufacturing, Inventory, Purchase, Sales, Point of Sale, Invoicing, CRM, Employees, Website/eCommerce, l10n_uz

## Atlas moduli qanday ishlaydi
- Kontent (`content.py`) o'rnatishda bazaga yoziladi, keyin hammasi **Jarayonlar atlasi → Sozlamalar**da kodsiz tahrirlanadi.
- Diagrammadagi har bir qadam Odoo modeliga ulanishi mumkin (`res_model` + `domain`): u yerda jonli hisoblagich chiqadi va qadam bosilsa tegishli yozuvlar ochiladi.
- Frontend: OWL client action (`static/src/atlas`), diagrammalar SVG, internet talab qilinmaydi.

## Asosiy xizmatga ulash (bir marta, administrator sifatida)
```powershell
powershell -ExecutionPolicy Bypass -File "C:\Users\User\Desktop\Humo bot\old-bakery\scripts\connect_service.ps1"
```

## Modulni yangilash
```powershell
& "C:\Program Files\Odoo 19.0.20260910\python\python.exe" "C:\Program Files\Odoo 19.0.20260910\server\odoo-bin" -c "C:\Program Files\Odoo 19.0.20260910\server\odoo.conf" -d the_old_bakery -u bakery_process_atlas --stop-after-init
```
