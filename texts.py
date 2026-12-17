"""Barcha matnlar shu yerda. Matnni o'zgartirish uchun faqat shu faylni tahrirlang."""

LANGS = ("uz", "ru")
CHOOSE_LANG = "🌐 Tilni tanlang / Выберите язык:"

CUR_NAME = {
    "RUB": {"uz": "rubl", "ru": "руб."},
    "UZS": {"uz": "so'm", "ru": "сум"},
}

TEXTS = {
    "uz": {
        # tugmalar
        "btn_report": "📊 Bugungi hisobot",
        "btn_month_report": "📅 Oylik hisobot",
        "btn_all_report": "📈 Umumiy hisobot",
        "btn_add_worker": "👷 Ishchi qo'shish",
        "btn_add_service": "🧾 Ish qo'shish",
        "btn_workers": "👥 Ishchilar",
        "btn_worker_stats": "👷‍♂️ Ishchilarning ishlari",
        "btn_services": "📋 Ishlar ro'yxati",
        "btn_edit_workers": "✏️ Ishchilarni tahrirlash",
        "btn_edit_services": "✏️ Ishlarni tahrirlash",
        "btn_lang": "🌐 Tilni o'zgartirish",
        "btn_add_customer": "🔧 Men mashinani tuzatishni boshlayapman",
        "btn_worker_add_car": "🚗 Yangi mashina qo'shish",
        "btn_admin_add_customer": "🚗 Mashina qabul qilish",
        "btn_edit_orders": "✏️ Mashinalarni tahrirlash",
        "btn_active_orders": "🛠️ Faol mashinalar",
        "btn_worker_arrived": "🟢 Men ishxonaga keldim",
        "btn_worker_left": "🔴 Men ishxonadan ketdim",
        "btn_complete_service": "✅ Xizmat tugadi",
        "btn_complete_named_service": "✅ {service} tugatildi",
        "btn_cancel": "❌ Bekor qilish",
        "btn_share_phone": "📱 Raqamni yuborish",
        "btn_cur_rub": "🇷🇺 Rubl (RUB)",
        "btn_cur_uzs": "🇺🇿 So'm (UZS)",
        "btn_edit": "✏️ Tahrirlash",
        "edit_worker_name": "👤 Ism-familiyani o'zgartirish",
        "edit_worker_specialty": "🔧 Kasbni o'zgartirish",
        "edit_worker_phone": "📱 Telefonni o'zgartirish",
        "edit_service_name": "🧾 Nomini o'zgartirish",
        "edit_service_price": "💰 Narxini o'zgartirish",
        "edit_service_currency": "💱 Valyutani o'zgartirish",
        "edit_worker_title": "👷 <b>Ishchini tahrirlash</b>\n\n👤 {name}\n🔧 {specialty}\n📱 +{phone}",
        "edit_service_title": "🧾 <b>Ishni tahrirlash</b>\n\n{name} — <b>{price}</b> {cur}",
        "edit_worker_ask_name": "Yangi ism-familiyani kiriting:",
        "edit_worker_ask_specialty": "Yangi kasbni kiriting:",
        "edit_worker_ask_phone": "Yangi telefon raqamini kiriting yoki kontakt yuboring:",
        "edit_service_ask_name": "Yangi ish nomini kiriting:",
        "edit_service_ask_name_uz": "Ish nomini o'zbek tilida kiriting:",
        "edit_service_ask_name_ru": "Ish nomini rus tilida kiriting:",
        "edit_service_ask_price": "Yangi narxni kiriting:",
        "edit_done": "✅ Tahrirlandi: {value}",
        "edit_failed": "❗ Ma'lumotni saqlab bo'lmadi. Qayta urinib ko'ring.",
        "edit_not_found": "❗ Bu ma'lumot topilmadi yoki o'chirilgan.",
        "btn_delete": "🗑️ O'chirish",
        "btn_delete_yes": "🗑️ Ha, o'chirish",
        "btn_cancel_action": "Bekor qilish",
        "delete_worker_confirm": "Ishchini o'chirishga rozimisiz?",
        "delete_service_confirm": "Ishni o'chirishga rozimisiz?",
        "delete_done": "✅ O'chirildi: {value}",
        "edit_workers_title": "✏️ <b>Ishchilarni tahrirlash</b> ({n} ta)",
        "edit_services_title": "✏️ <b>Ishlarni tahrirlash</b> ({n} ta)",
        "edit_orders_title": "✏️ <b>Qabul qilingan mashinalar</b> ({n} ta)",
        "edit_orders_empty": "Hozircha faol qabul qilingan mashinalar yo'q.",
        "edit_order_title": "🚗 <b>Mashina:</b> <b>{plate}</b>\n\n🧾 Xizmatlar:\n{services}",
        "edit_order_plate": "🚗 Raqamini o'zgartirish",
        "edit_order_services": "🧾 Xizmatlarini tahrirlash",
        "edit_order_ask_plate": "Yangi mashina raqamini kiriting:",
        "edit_order_services_title": "🧾 <b>{plate}</b> xizmatlari.\nNarxini o'zgartirish uchun xizmatni bosing yoki o'chiring:",
        "edit_order_add_service": "➕ Xizmat qo'shish",
        "edit_order_back": "⬅️ Orqaga",
        "delete_order_confirm": "Qabul qilingan mashinani o'chirishga rozimisiz?",
        "edit_order_item_last": "❗ Oxirgi xizmatni o'chirib bo'lmaydi. Butun mashinani o'chirish tugmasidan foydalaning.",
        "edit_order_item_deleted": "✅ Xizmat o'chirildi.",
        "edit_order_items_added": "✅ Mashinaga yangi xizmatlar qo'shildi: <b>{plate}</b>",
        "order_item_done_tag": "✅",
        "order_item_active_tag": "🛠️",
        "btn_services_done": "✅ Xizmatlarni tanlashni tugatish",
        "customer_plate_ask": "🚗 Kelgan mashinaning raqamini kiriting (masalan: 01 A 101 yoki А123ВС77):",
        "customer_plate_bad": "❗ Mashina raqami noto'g'ri. Kamida 3 ta belgi kiriting:",
        "customer_services_ask": "Bu mashinada o'zingiz bajarayotgan xizmatlarni tanlang. Bir nechtasini tanlashingiz mumkin:",
        "admin_services_ask": "Mashina uchun qilinadigan ishlarni ro'yxatdan tanlang va/yoki xabar qilib yozing.\n\nMasalan: <code>svarkalash, kraskalash</code> (narxini keyin tanlaysiz) yoki <code>kraskalash 500 rubl</code>",
        "admin_custom_services_bad": "❗ Format noto'g'ri. Ish nomini yozing.\nNamuna: <code>svarkalash, kraskalash</code>",
        "admin_custom_services_added": "➕ Xizmatlar qo'shildi. Yana qo'shishingiz yoki tugatish tugmasini bosishingiz mumkin:\n\n{services}",
        "price_pending_short": "⏳ narx tanlanadi",
        "btn_price_custom": "✏️ O'zim yozaman",
        "ask_custom_service_price": "💰 <b>«{name}»</b> xizmati uchun narxni tanlang:",
        "ask_manual_service_price": "✏️ <b>«{name}»</b> xizmati uchun summani kiriting (masalan: 1500 yoki 150000 so'm):",
        "admin_select_worker": "Mashina ustidan ishlaydigan ishchini tanlang:",
        "admin_customer_added": "✅ Mashina qabul qilindi:\n\n🚗 Mashina: <b>{plate}</b>\n🧾 Xizmatlar:\n{services}\n\nℹ️ Ishchilar mashina raqamini kiritib o'z xizmatlarini tanlab ishni boshlashlari mumkin.",
        "customer_no_services": "❗ Kamida bitta xizmatni tanlang.",
        "worker_car_not_found": "❗ <b>{plate}</b> raqamli faol mashina topilmadi. Avval admin mashinani kiritishi kerak.\nQaytadan raqam kiriting yoki bekor qiling:",
        "worker_car_not_found_with_list": "❗ <b>{plate}</b> raqamli faol mashina topilmadi.\nQaytadan raqam kiriting yoki quyidagi tayyor mashinalardan birini tanlang:",
        "worker_car_all_taken": "ℹ️ <b>{plate}</b> mashinasining barcha xizmatlari allaqachon ishchilar tomonidan olingan.\nBoshqa mashina raqamini kiriting yoki bekor qiling:",
        "worker_select_car_services": "🚗 Mashina: <b>{plate}</b>\n\nO'zingiz bajaradigan xizmatlarni tanlang (bir yoki bir nechta) va tugatish tugmasini bosing:",
        "worker_items_already_taken": "❗ Tanlangan xizmatlardan biri boshqa ishchi tomonidan olinib bo'lindi. Qolganlaridan tanlang.",
        "customer_added_worker": "✅ Ish boshlandi!\n\n🚗 Mashina: <b>{plate}</b>\n🧾 Men bajarayotgan xizmatlar:\n{services}",
        "customer_admin_notice": "🛠️ <b>Ishchi ish boshladi</b>\n\n👷 Ishchi: {worker}\n🚗 Mashina: <b>{plate}</b>\n🧾 Bajaradigan xizmatlari:\n{services}",
        "worker_added_car_admin_notice": "🚗 <b>Ishchi yangi mashina qo'shdi</b>\n\n👷 Ishchi: {worker}\n🚗 Mashina: <b>{plate}</b>\n🧾 Xizmatlar:\n{services}",
        "customer_admin_notice_public": "🧾 <b>Yangi mijoz xizmat tanladi</b>\n\nMijoz: {customer}\nXizmatlar:\n{services}",
        "customer_service_ask": "Qaysi xizmatdan foydalanmoqchisiz? Bir nechta xizmatni tanlashingiz mumkin:",
        "customer_service_done": "✅ Tanlangan xizmatlar:\n{services}\n\n💰 <b>{totals}</b> pul olib kelishingiz so'raladi.\n\n📞 Telefon: +7 (909) 660-89-09\n📞 Telefon: +7 (916) 131-00-01\n📍 Manzil: Varshavskoe shosse, 170G\n\nSizni ishxonamizda kutamiz!",
        "customer_no_services": "❗ Kamida bitta xizmatni tanlang.",
        # umumiy
        "welcome_admin": "👋 Salom, admin! Kerakli bo'limni tanlang.",
        "welcome_worker": "👋 Salom, <b>{name}</b>!\nSiz ustaxonada <b>{specialty}</b> sifatida ro'yxatdan o'tgansiz.\n\nIshchi paneli tez orada qo'shiladi.",
        "welcome_customer": "👋 Assalomu alaykum! Avtoustaxonamizga xush kelibsiz.\n\nBuyurtma berish va boshqa imkoniyatlar tez orada qo'shiladi.",
        "worker_linked_notice": "✅ Siz ustaxonada <b>{specialty}</b> sifatida qo'shildingiz.\n\nMenyuni yangilash uchun /start bosing.",
        "share_phone_ask": "Davom etish uchun pastdagi tugma orqali telefon raqamingizni yuboring 👇",
        "phone_not_yours": "Iltimos, faqat o'zingizning raqamingizni yuboring (pastdagi tugma orqali).",
        "cancelled": "❎ Bekor qilindi.",
        # hisobot
        "report_title": "📊 <b>Bugungi hisobot</b> — {date}",
        "report_arrived": "🚗 Kelgan mashinalar: <b>{n}</b>",
        "report_done": "✅ Tugatilgan ishlar: <b>{n}</b>",
        "report_income": "💰 Tushum:",
        "scheduled_report_title": "🌙 <b>Kundalik hisobot</b> — {date}",
        "report_month_title": "📅 <b>Oylik hisobot</b> — {month}",
        "report_all_title": "📈 <b>Umumiy hisobot</b>",
        "worker_stats_select": "👷‍♂️ Oylik ko'rsatkichini ko'rish uchun ishchini tanlang:",
        "worker_stats_card": (
            "👷‍♂️ <b>Ishchi oylik hisoboti</b> — {month}\n\n"
            "👤 Ishchi: <b>{name}</b>\n"
            "🔧 Kasbi: {specialty}\n\n"
            "📅 Ishga kelgan kunlari: <b>{days}</b> kun\n"
            "⏱️ Jami ishlagan vaqti: <b>{worked}</b>\n"
            "🚗 Tuzatgan mashinalari: <b>{cars}</b> ta\n\n"
            "💰 Ustaxonaga keltirgan tushumi:\n{income}"
        ),
        "scheduled_workers_month_title": "📆 <b>Oy yakuni: ishchilarning ishlari</b> — {month}",
        "scheduled_worker_month_item": (
            "👷‍♂️ <b>{name}</b> ({specialty})\n"
            "   📅 Kelgan kunlari: <b>{days}</b> kun\n"
            "   ⏱️ Ishlagan vaqti: <b>{worked}</b>\n"
            "   🚗 Tuzatgan mashinalari: <b>{cars}</b> ta\n"
            "   💰 Keltirgan tushumi: {income}"
        ),
        "worker_active_empty": "Faol mashina yo'q.",
        "worker_active_title": "🛠️ <b>Faol mashinalar</b>",
        "worker_order_item": "🚗 Mashina: <b>{plate}</b>\n🧾 Xizmat: {service}",
        "worker_item_done": "✅ Xizmat tugatildi: {service}",
        "worker_order_done": "🏁 Mashinaning barcha xizmatlari tugadi: <b>{plate}</b>",
        "worker_arrived_ask_video": "🎥 Ishxonaga kelganingizni tasdiqlash uchun <b>dumaloq video xabar</b> yuboring:",
        "worker_left_ask_video": "🎥 Ishxonadan ketayotganingizni tasdiqlash uchun <b>dumaloq video xabar</b> yuboring:",
        "worker_arrived_need_video_note": "❗ Iltimos, matn yoki oddiy fayl emas, aynan <b>dumaloq video xabar</b> yuboring (yoki bekor qiling):",
        "worker_arrived_done": "✅ Kelganingiz tasdiqlandi ({time}). Adminga video xabaringiz yuborildi!",
        "worker_left_done": "👋 Ketganingiz tasdiqlandi ({time}).\n⏱️ Ishlagan vaqtingiz: <b>{duration}</b>\nAdminga video xabaringiz yuborildi!",
        "worker_left_done_no_arrival": "👋 Ketganingiz tasdiqlandi ({time}). Adminga video xabaringiz yuborildi!",
        "worker_arrived_admin_notice": "🟢 <b>Ishchi ishxonaga keldi</b>\n\n👷 Ishchi: {worker}\n🔧 Kasbi: {specialty}\n📱 Telefon: +{phone}\n🕒 Vaqt: <b>{time}</b>\n\n🎥 Video xabari quyida 👇",
        "worker_must_check_in": "❗ Mashina tuzatish uchun avval «🟢 Men ishxonaga keldim» tugmasini bosib, dumaloq video xabar yuboring.",
        "worker_left_need_check_in": "❗ Siz hali ishxonaga kelganingizni qayd etmagansiz. Avval «🟢 Men ishxonaga keldim» tugmasini bosib, dumaloq video xabar yuboring.",
        "worker_already_checked_in": "ℹ️ Siz bugun allaqachon ishxonaga kelganingizni qayd etgansiz. Ketish uchun «🔴 Men ishxonadan ketdim» tugmasidan foydalaning.",
        "worker_left_admin_notice": (
            "🔴 <b>Ishchi ishxonadan ketdi</b>\n\n"
            "👷 Ishchi: {worker}\n"
            "🔧 Kasbi: {specialty}\n"
            "📱 Telefon: +{phone}\n"
            "🕒 Kelgan vaqti: <b>{arrived}</b>\n"
            "🕔 Ketgan vaqti: <b>{left}</b>\n"
            "⏱️ Ishlagan vaqti: <b>{duration}</b>\n"
            "✅ Tugatgan xizmatlari: <b>{done_count}</b> ta\n"
            "🛠️ Faol qolgan xizmatlari: <b>{active_count}</b> ta\n\n"
            "🎥 Video xabari quyida 👇"
        ),
        "unknown_time": "Belgilanmagan",
        # ishchi qo'shish
        "aw_ask_name": "👷 Yangi ishchi.\n\nIsm va familiyasini kiriting:",
        "aw_ask_specialty": "Kasbini kiriting (masalan: Kraskachi, Motorchi, Elektrik):",
        "aw_ask_phone": "Ishchining Telegramdagi telefon raqamini kiriting (masalan: +998901234567 yoki +79991234567).\nYoki uning kontaktini yuboring.",
        "aw_bad_name": "❗ Ism familya 3 tadan 100 tagacha belgidan iborat bo'lishi kerak. Qaytadan kiriting:",
        "aw_bad_specialty": "❗ Kasb 2 tadan 60 tagacha belgidan iborat bo'lishi kerak. Qaytadan kiriting:",
        "aw_bad_phone": "❗ Raqam noto'g'ri. Namuna: +998901234567 yoki +79991234567. Qaytadan kiriting:",
        "aw_duplicate": "❗ Bu raqam bilan ishchi allaqachon qo'shilgan. Boshqa raqam kiriting yoki bekor qiling:",
        "aw_done": "✅ Ishchi qo'shildi:\n\n👤 {name}\n🔧 {specialty}\n📱 {phone}\n\nIshchi botga /start bosib, o'z raqamini yuborganda bot uni avtomatik taniydi.",
        "aw_done_linked": "✅ Ishchi qo'shildi va botga ulandi:\n\n👤 {name}\n🔧 {specialty}\n📱 {phone}\n\nIshchiga xabar yuborildi.",
        # ish (xizmat) qo'shish
        "as_ask_name": "🧾 Yangi ish.\n\nIsh nomini kiriting (masalan: Kraskalash):",
        "as_ask_name_uz": "🧾 Yangi ish.\n\nIsh nomini o'zbek tilida kiriting (masalan: Rang berish):",
        "as_ask_name_ru": "Ish nomini rus tilida kiriting (masalan: Покраска):",
        "as_bad_name": "❗ Nom 2 tadan 80 tagacha belgidan iborat bo'lishi kerak. Qaytadan kiriting:",
        "as_ask_price": "Narxini tanlang yoki «✏️ O'zim yozaman» tugmasini bosing:",
        "as_ask_price_manual": "Narxini kiriting (faqat raqam, masalan: 500 yoki 150000):",
        "as_bad_price": "❗ Narx faqat butun musbat son bo'lishi kerak (masalan: 500 yoki 150 000). Qaytadan kiriting:",
        "as_ask_currency": "Valyutani tanlang:",
        "as_use_buttons": "Iltimos, valyutani yuqoridagi tugmalar orqali tanlang.",
        "as_done": "✅ Ish qo'shildi:\n\n🧾 {name} — <b>{price}</b> {cur}",
        "as_duplicate": "❗ «{name}» ishi shu valyutada allaqachon mavjud.",
        # ro'yxatlar
        "workers_title": "👥 <b>Ishchilar</b> ({n} ta)\n",
        "workers_empty": "Hozircha ishchilar yo'q.",
        "worker_linked": "✅ botga ulangan",
        "worker_pending": "⏳ botga hali kirmagan",
        "services_title": "📋 <b>Ishlar ro'yxati</b> ({n} ta)\n",
        "services_empty": "Hozircha ishlar qo'shilmagan.",
        # test
        "demo_added": "🧪 Test ma'lumotlari qo'shildi. Endi «Bugungi hisobot» ni bosing.",
        "demo_cleared": "🧹 Test ma'lumotlari o'chirildi.",
    },
    "ru": {
        "btn_report": "📊 Отчёт за сегодня",
        "btn_month_report": "📅 Месячный отчёт",
        "btn_all_report": "📈 Общий отчёт",
        "btn_add_worker": "👷 Добавить сотрудника",
        "btn_add_service": "🧾 Добавить услугу",
        "btn_workers": "👥 Сотрудники",
        "btn_worker_stats": "👷‍♂️ Работа сотрудников",
        "btn_services": "📋 Список услуг",
        "btn_edit_workers": "✏️ Редактировать сотрудников",
        "btn_edit_services": "✏️ Редактировать услуги",
        "btn_lang": "🌐 Сменить язык",
        "btn_add_customer": "🔧 Я начинаю ремонт машины",
        "btn_worker_add_car": "🚗 Добавить новую машину",
        "btn_admin_add_customer": "🚗 Принять машину",
        "btn_edit_orders": "✏️ Редактировать машины",
        "btn_active_orders": "🛠️ Активные машины",
        "btn_worker_arrived": "🟢 Я пришёл в мастерскую",
        "btn_worker_left": "🔴 Я ушёл из мастерской",
        "btn_complete_service": "✅ Услуга выполнена",
        "btn_complete_named_service": "✅ {service} выполнено",
        "btn_cancel": "❌ Отмена",
        "btn_share_phone": "📱 Отправить номер",
        "btn_cur_rub": "🇷🇺 Рубль (RUB)",
        "btn_cur_uzs": "🇺🇿 Сум (UZS)",
        "btn_edit": "✏️ Редактировать",
        "edit_worker_name": "👤 Изменить ФИО",
        "edit_worker_specialty": "🔧 Изменить специальность",
        "edit_worker_phone": "📱 Изменить телефон",
        "edit_service_name": "🧾 Изменить название",
        "edit_service_price": "💰 Изменить цену",
        "edit_service_currency": "💱 Изменить валюту",
        "edit_worker_title": "👷 <b>Редактирование сотрудника</b>\n\n👤 {name}\n🔧 {specialty}\n📱 +{phone}",
        "edit_service_title": "🧾 <b>Редактирование услуги</b>\n\n{name} — <b>{price}</b> {cur}",
        "edit_worker_ask_name": "Введите новое имя и фамилию:",
        "edit_worker_ask_specialty": "Введите новую специальность:",
        "edit_worker_ask_phone": "Введите новый номер или отправьте контакт:",
        "edit_service_ask_name": "Введите новое название услуги:",
        "edit_service_ask_name_uz": "Введите название услуги на узбекском:",
        "edit_service_ask_name_ru": "Введите название услуги на русском:",
        "edit_service_ask_price": "Введите новую цену:",
        "edit_done": "✅ Сохранено: {value}",
        "edit_failed": "❗ Не удалось сохранить данные. Повторите попытку.",
        "edit_not_found": "❗ Запись не найдена или удалена.",
        "btn_delete": "🗑️ Удалить",
        "btn_delete_yes": "🗑️ Да, удалить",
        "btn_cancel_action": "Отмена",
        "delete_worker_confirm": "Удалить сотрудника?",
        "delete_service_confirm": "Удалить услугу?",
        "delete_done": "✅ Удалено: {value}",
        "edit_workers_title": "✏️ <b>Редактирование сотрудников</b> ({n})",
        "edit_services_title": "✏️ <b>Редактирование услуг</b> ({n})",
        "edit_orders_title": "✏️ <b>Принятые машины</b> ({n})",
        "edit_orders_empty": "Активных принятых машин пока нет.",
        "edit_order_title": "🚗 <b>Машина:</b> <b>{plate}</b>\n\n🧾 Услуги:\n{services}",
        "edit_order_plate": "🚗 Изменить номер",
        "edit_order_services": "🧾 Редактировать услуги",
        "edit_order_ask_plate": "Введите новый номер машины:",
        "edit_order_services_title": "🧾 Услуги для <b>{plate}</b>.\nНажмите на услугу для изменения цены или удалите:",
        "edit_order_add_service": "➕ Добавить услугу",
        "edit_order_back": "⬅️ Назад",
        "delete_order_confirm": "Удалить принятую машину?",
        "edit_order_item_last": "❗ Нельзя удалить последнюю услугу. Используйте кнопку удаления машины.",
        "edit_order_item_deleted": "✅ Услуга удалена.",
        "edit_order_items_added": "✅ К машине добавлены новые услуги: <b>{plate}</b>",
        "order_item_done_tag": "✅",
        "order_item_active_tag": "🛠️",
        "btn_services_done": "✅ Завершить выбор услуг",
        "customer_plate_ask": "🚗 Введите номер приехавшей машины (пример: 01 A 101 или А123ВС77):",
        "customer_plate_bad": "❗ Неверный номер машины. Введите не менее 3 символов:",
        "customer_services_ask": "Выберите услуги, которые вы будете выполнять на этой машине. Можно выбрать несколько:",
        "admin_services_ask": "Выберите услуги из списка и/или напишите их названия сообщением.\n\nНапример: <code>сварка, покраска</code> (цену выберете далее) или <code>покраска 500 руб</code>",
        "admin_custom_services_bad": "❗ Неверный формат. Напишите название услуги.\nПример: <code>сварка, покраска</code>",
        "admin_custom_services_added": "➕ Услуги добавлены. Можете добавить ещё или нажать кнопку завершения:\n\n{services}",
        "price_pending_short": "⏳ цена позже",
        "btn_price_custom": "✏️ Ввести вручную",
        "ask_custom_service_price": "💰 Выберите цену для услуги <b>«{name}»</b>:",
        "ask_manual_service_price": "✏️ Введите сумму для услуги <b>«{name}»</b> (например: 1500 или 150000 сум):",
        "admin_select_worker": "Выберите сотрудника для обслуживания машины:",
        "admin_customer_added": "✅ Машина принята:\n\n🚗 Машина: <b>{plate}</b>\n🧾 Услуги:\n{services}\n\nℹ️ Сотрудники могут ввести номер машины, выбрать свои услуги и начать работу.",
        "customer_no_services": "❗ Выберите хотя бы одну услугу.",
        "worker_car_not_found": "❗ Активная машина с номером <b>{plate}</b> не найдена. Сначала администратор должен принять машину.\nВведите номер снова или отмените:",
        "worker_car_not_found_with_list": "❗ Активная машина с номером <b>{plate}</b> не найдена.\nВведите номер снова или выберите одну из принятых машин ниже:",
        "worker_car_all_taken": "ℹ️ Все услуги по машине <b>{plate}</b> уже разобраны сотрудниками.\nВведите другой номер или отмените:",
        "worker_select_car_services": "🚗 Машина: <b>{plate}</b>\n\nВыберите услуги, которые будете выполнять (одну или несколько), и нажмите завершить:",
        "worker_items_already_taken": "❗ Одна из выбранных услуг уже взята другим сотрудником. Выберите из оставшихся.",
        "customer_added_worker": "✅ Работа начата!\n\n🚗 Машина: <b>{plate}</b>\n🧾 Выбранные мной услуги:\n{services}",
        "customer_admin_notice": "🛠️ <b>Сотрудник начал работу</b>\n\n👷 Сотрудник: {worker}\n🚗 Машина: <b>{plate}</b>\n🧾 Выбранные услуги:\n{services}",
        "worker_added_car_admin_notice": "🚗 <b>Сотрудник добавил новую машину</b>\n\n👷 Сотрудник: {worker}\n🚗 Машина: <b>{plate}</b>\n🧾 Услуги:\n{services}",
        "customer_admin_notice_public": "🧾 <b>Новый клиент выбрал услуги</b>\n\nКлиент: {customer}\nУслуги:\n{services}",
        "customer_service_ask": "Какие услуги вам нужны? Можно выбрать несколько:",
        "customer_service_done": "✅ Выбранные услуги:\n{services}\n\n💰 Просим Вас привести <b>{totals}</b>.\n\n📞 Телефон: +7 (909) 660-89-09\n📞 Телефон: +7 (916) 131-00-01\n📍 Адрес: Варшавское шоссе, 170G\n\nЖдём Вас в нашей мастерской!",
        "customer_no_services": "❗ Выберите хотя бы одну услугу.",
        "welcome_admin": "👋 Здравствуйте, администратор! Выберите нужный раздел.",
        "welcome_worker": "👋 Здравствуйте, <b>{name}</b>!\nВы зарегистрированы в мастерской как <b>{specialty}</b>.\n\nПанель сотрудника скоро появится.",
        "welcome_customer": "👋 Здравствуйте! Добро пожаловать в наш автосервис.\n\nЗапись на обслуживание и другие возможности скоро появятся.",
        "worker_linked_notice": "✅ Вы добавлены в мастерскую как <b>{specialty}</b>.\n\nНажмите /start, чтобы обновить меню.",
        "share_phone_ask": "Чтобы продолжить, отправьте свой номер телефона кнопкой ниже 👇",
        "phone_not_yours": "Пожалуйста, отправьте только свой номер (кнопкой ниже).",
        "cancelled": "❎ Отменено.",
        "report_title": "📊 <b>Отчёт за сегодня</b> — {date}",
        "report_arrived": "🚗 Приехало машин: <b>{n}</b>",
        "report_done": "✅ Завершено работ: <b>{n}</b>",
        "report_income": "💰 Выручка:",
        "scheduled_report_title": "🌙 <b>Ежедневный отчёт</b> — {date}",
        "report_month_title": "📅 <b>Месячный отчёт</b> — {month}",
        "report_all_title": "📈 <b>Общий отчёт</b>",
        "worker_stats_select": "👷‍♂️ Выберите сотрудника для просмотра отчёта за этот месяц:",
        "worker_stats_card": (
            "👷‍♂️ <b>Отчёт по сотруднику за месяц</b> — {month}\n\n"
            "👤 Сотрудник: <b>{name}</b>\n"
            "🔧 Специальность: {specialty}\n\n"
            "📅 Выходов на работу: <b>{days}</b> дн.\n"
            "⏱️ Отработано времени: <b>{worked}</b>\n"
            "🚗 Отремонтировано машин: <b>{cars}</b>\n\n"
            "💰 Принёс выручки в мастерскую:\n{income}"
        ),
        "scheduled_workers_month_title": "📆 <b>Итоги месяца: работа сотрудников</b> — {month}",
        "scheduled_worker_month_item": (
            "👷‍♂️ <b>{name}</b> ({specialty})\n"
            "   📅 Выходов: <b>{days}</b> дн.\n"
            "   ⏱️ Отработано: <b>{worked}</b>\n"
            "   🚗 Отремонтировано машин: <b>{cars}</b>\n"
            "   💰 Выручка: {income}"
        ),
        "worker_active_empty": "Активных машин нет.",
        "worker_active_title": "🛠️ <b>Активные машины</b>",
        "worker_order_item": "🚗 Машина: <b>{plate}</b>\n🧾 Услуга: {service}",
        "worker_item_done": "✅ Услуга выполнена: {service}",
        "worker_order_done": "🏁 Все услуги для машины выполнены: <b>{plate}</b>",
        "worker_arrived_ask_video": "🎥 Чтобы подтвердить приход в мастерскую, отправьте <b>круглое видеосообщение</b> (видеокружок):",
        "worker_left_ask_video": "🎥 Чтобы подтвердить уход из мастерской, отправьте <b>круглое видеосообщение</b> (видеокружок):",
        "worker_arrived_need_video_note": "❗ Пожалуйста, отправьте именно <b>круглое видеосообщение</b> (или нажмите отмена):",
        "worker_arrived_done": "✅ Приход подтверждён ({time}). Ваше видеосообщение отправлено администратору!",
        "worker_left_done": "👋 Уход подтверждён ({time}).\n⏱️ Отработанное время: <b>{duration}</b>\nВаше видеосообщение отправлено администратору!",
        "worker_left_done_no_arrival": "👋 Уход подтверждён ({time}). Ваше видеосообщение отправлено администратору!",
        "worker_arrived_admin_notice": "🟢 <b>Сотрудник пришёл в мастерскую</b>\n\n👷 Сотрудник: {worker}\n🔧 Специальность: {specialty}\n📱 Телефон: +{phone}\n🕒 Время: <b>{time}</b>\n\n🎥 Видеосообщение ниже 👇",
        "worker_must_check_in": "❗ Чтобы ремонтировать машину, сначала нажмите «🟢 Я пришёл в мастерскую» и отправьте круглое видеосообщение.",
        "worker_left_need_check_in": "❗ Вы ещё не отметили приход в мастерскую. Сначала нажмите «🟢 Я пришёл в мастерскую» и отправьте круглое видеосообщение.",
        "worker_already_checked_in": "ℹ️ Вы уже отметили приход сегодня. Чтобы отметить уход, используйте «🔴 Я ушёл из мастерской».",
        "worker_left_admin_notice": (
            "🔴 <b>Сотрудник ушёл из мастерской</b>\n\n"
            "👷 Сотрудник: {worker}\n"
            "🔧 Специальность: {specialty}\n"
            "📱 Телефон: +{phone}\n"
            "🕒 Пришёл: <b>{arrived}</b>\n"
            "🕔 Ушёл: <b>{left}</b>\n"
            "⏱️ Отработал: <b>{duration}</b>\n"
            "✅ Выполнено услуг: <b>{done_count}</b>\n"
            "🛠️ Осталось активных: <b>{active_count}</b>\n\n"
            "🎥 Видеосообщение ниже 👇"
        ),
        "unknown_time": "Не отмечен",
        "aw_ask_name": "👷 Новый сотрудник.\n\nВведите имя и фамилию:",
        "aw_ask_specialty": "Введите специальность (например: Маляр, Моторист, Электрик):",
        "aw_ask_phone": "Введите номер телефона сотрудника, привязанный к Telegram (например: +998901234567 или +79991234567).\nИли отправьте его контакт.",
        "aw_bad_name": "❗ Имя и фамилия должны содержать от 3 до 100 символов. Введите ещё раз:",
        "aw_bad_specialty": "❗ Специальность должна содержать от 2 до 60 символов. Введите ещё раз:",
        "aw_bad_phone": "❗ Неверный номер. Пример: +998901234567 или +79991234567. Введите ещё раз:",
        "aw_duplicate": "❗ Сотрудник с таким номером уже добавлен. Введите другой номер или отмените:",
        "aw_done": "✅ Сотрудник добавлен:\n\n👤 {name}\n🔧 {specialty}\n📱 {phone}\n\nКогда сотрудник нажмёт /start и отправит свой номер, бот узнает его автоматически.",
        "aw_done_linked": "✅ Сотрудник добавлен и привязан к боту:\n\n👤 {name}\n🔧 {specialty}\n📱 {phone}\n\nСотруднику отправлено уведомление.",
        "as_ask_name": "🧾 Новая услуга.\n\nВведите название (например: Покраска):",
        "as_ask_name_uz": "🧾 Новая услуга.\n\nСначала введите название на узбекском (например: Rang berish):",
        "as_ask_name_ru": "Теперь введите название на русском (например: Покраска):",
        "as_bad_name": "❗ Название должно содержать от 2 до 80 символов. Введите ещё раз:",
        "as_ask_price": "Выберите цену или нажмите «✏️ Ввести вручную»:",
        "as_ask_price_manual": "Введите цену (только число, например: 500 или 150000):",
        "as_bad_price": "❗ Цена должна быть целым положительным числом (например: 500 или 150 000). Введите ещё раз:",
        "as_ask_currency": "Выберите валюту:",
        "as_use_buttons": "Пожалуйста, выберите валюту кнопками выше.",
        "as_done": "✅ Услуга добавлена:\n\n🧾 {name} — <b>{price}</b> {cur}",
        "as_duplicate": "❗ Услуга «{name}» в этой валюте уже существует.",
        "workers_title": "👥 <b>Сотрудники</b> ({n})\n",
        "workers_empty": "Сотрудников пока нет.",
        "worker_linked": "✅ подключён к боту",
        "worker_pending": "⏳ ещё не заходил в бота",
        "services_title": "📋 <b>Список услуг</b> ({n})\n",
        "services_empty": "Услуги пока не добавлены.",
        "demo_added": "🧪 Тестовые данные добавлены. Теперь нажмите «Отчёт за сегодня».",
        "demo_cleared": "🧹 Тестовые данные удалены.",
    },
}


def t(lang: str, key: str, **kwargs) -> str:
    text = TEXTS.get(lang, TEXTS["uz"])[key]
    return text.format(**kwargs) if kwargs else text


def variants(key: str) -> set:
    """Tugma matnining barcha tillardagi variantlari (tugma bosilganini aniqlash uchun)."""
    return {TEXTS[lang][key] for lang in TEXTS}
