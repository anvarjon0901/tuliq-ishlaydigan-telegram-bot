"""
Stars Shop Bot - User Handlers
To'liq tayyor versiya - Barcha funksiyalar bilan
"""
import logging
import time
from telebot import TeleBot, types
from config import Config, Messages, DefaultSettings
from database import (
    create_user, get_user, update_user, get_settings,
    get_user_orders, get_user_transactions, get_user_by_referral, 
    get_order, update_order
)
from keyboards import (
    main_menu_kb, quantity_kb, gifts_kb, vip_packages_kb,
    profile_kb, balance_topup_kb, referral_kb, payment_method_kb,
    order_detail_kb, back_kb
)
from utils import (
    format_time, format_money, format_stars, is_vip_active,
    get_vip_days_left, generate_user_profile_text,
    generate_order_text, generate_referral_link, parse_referral_code
)
from services.order_service import OrderService
from services.vip_service import VIPService
from services.referral_service import ReferralService

logger = logging.getLogger(__name__)

user_states = {}


def register_user_handlers(bot: TeleBot):
    """Barcha user handlerlarni ro'yxatdan o'tkazish"""

    @bot.message_handler(commands=['start', 'help'])
    def start_handler(message: types.Message):
        try:
            user = message.from_user
            referrer_id = None
            
            if message.text.startswith('/start '):
                payload = message.text.split(' ', 1)[1]
                ref_code = parse_referral_code(payload)
                if ref_code:
                    referrer = get_user_by_referral(ref_code)
                    if referrer and referrer['user_id'] != user.id:
                        referrer_id = referrer['user_id']
            
            existing_user = get_user(user.id)
            if not existing_user:
                full_name = f"{user.first_name or ''} {user.last_name or ''}".strip()
                create_user(user.id, user.username, full_name, referrer_id)
                
                if referrer_id:
                    try:
                        bot.send_message(referrer_id, f"🎉 Yangi referal: @{user.username or 'Foydalanuvchi'}")
                    except:
                        pass
            else:
                update_user(user.id, last_active=int(time.time()))
            
            settings = get_settings()
            welcome_text = (
                "🌟 Stars Shop botiga xush kelibsiz!\n\n"
                "📌 Xizmatlar:\n"
                "• ⭐ Profil uchun Stars\n"
                "• 📝 Post uchun Stars\n"
                "• 🎁 Giftlar\n"
                "• 👑 VIP obuna\n\n"
                f"💎 Narx: 1 Stars = {settings['star_price']:,} so'm"
            )
            
            is_admin = user.id == Config.ADMIN_ID
            bot.send_message(message.chat.id, welcome_text, reply_markup=main_menu_kb(is_admin))
            
        except Exception as e:
            logger.error(f"start_handler: {e}")
            bot.send_message(message.chat.id, "Xatolik!")

    @bot.message_handler(func=lambda m: m.text == "⭐ Profil uchun Stars")
    def profile_stars_handler(message: types.Message):
        try:
            settings = get_settings()
            text = f"⭐ Profil uchun Stars\n\nMinimal: {settings['min_stars']} Stars\nMiqdorni tanlang:"
            bot.send_message(message.chat.id, text, reply_markup=quantity_kb(settings['min_stars']))
            user_states[message.from_user.id] = {'action': 'profile_stars'}
        except Exception as e:
            logger.error(f"profile_stars: {e}")

    @bot.message_handler(func=lambda m: m.text == "📝 Post uchun Stars")
    def post_stars_handler(message: types.Message):
        try:
            settings = get_settings()
            text = f"📝 Post uchun Stars\n\nMinimal: {settings['post_min']} Stars\nMiqdorni tanlang:"
            bot.send_message(message.chat.id, text, reply_markup=quantity_kb(settings['post_min']))
            user_states[message.from_user.id] = {'action': 'post_stars'}
        except Exception as e:
            logger.error(f"post_stars: {e}")

    @bot.message_handler(func=lambda m: m.text == "🎁 Giftlar")
    def gifts_handler(message: types.Message):
        try:
            settings = get_settings()
            text = "🎁 Giftlar ro'yxati:"
            bot.send_message(message.chat.id, text, reply_markup=gifts_kb(settings['gift_prices']))
        except Exception as e:
            logger.error(f"gifts: {e}")

    @bot.message_handler(func=lambda m: m.text == "👑 VIP Obuna")
    def vip_handler(message: types.Message):
        try:
            settings = get_settings()
            vip_info = VIPService.get_vip_info(message.from_user.id, settings)
            
            if vip_info.get('is_vip'):
                text = f"👑 VIP Status\n\nQolgan: {vip_info['days_left']} kun\nChegirma: {vip_info['discount']}%"
            else:
                text = f"👑 VIP OBUNA\n\nChegirma: {settings['vip_discount']}%\nPaket tanlang:"
            
            bot.send_message(message.chat.id, text, reply_markup=vip_packages_kb(settings['vip_prices'], settings['star_price']))
        except Exception as e:
            logger.error(f"vip: {e}")

    @bot.message_handler(func=lambda m: m.text == "💼 Mening hisobim")
    def my_account_handler(message: types.Message):
        try:
            user = get_user(message.from_user.id)
            settings = get_settings()
            if not user:
                bot.send_message(message.chat.id, "Xatolik!")
                return
            
            ref_stats = ReferralService.get_referral_stats(user['user_id'])
            user['total_referrals'] = ref_stats.get('total_referrals', 0)
            
            text = generate_user_profile_text(user, settings)
            bot.send_message(message.chat.id, text, reply_markup=profile_kb(is_vip_active(user)))
        except Exception as e:
            logger.error(f"my_account: {e}")

    @bot.message_handler(func=lambda m: m.text == "🔗 Referal tizimi")
    def referral_handler(message: types.Message):
        try:
            user = get_user(message.from_user.id)
            settings = get_settings()
            stats = ReferralService.get_referral_stats(user['user_id'])
            bot_info = bot.get_me()
            ref_link = generate_referral_link(bot_info.username, stats['referral_code'])
            
            text = f"🔗 REFERAL\n\nTaklif qilganlar: {stats['total_referrals']}\nTopilgan: {stats['total_earned']} ⭐\n\n{ref_link}"
            bot.send_message(message.chat.id, text, reply_markup=referral_kb(ref_link))
        except Exception as e:
            logger.error(f"referral: {e}")

    @bot.message_handler(func=lambda m: m.text == "ℹ️ Qanday ishlaydi")
    def how_it_works_handler(message: types.Message):
        text = "📖 QANDAY ISHLAYDI:\n\n1. Mahsulot tanlang\n2. To'lov qiling\n3. Admin tasdiqlaydi\n\n⏳ 5-30 daqiqa"
        bot.send_message(message.chat.id, text)

    @bot.message_handler(func=lambda m: m.text == "📞 Admin bilan bog'lanish")
    def contact_admin_handler(message: types.Message):
        text = "📞 Savolingizni yozing:"
        bot.send_message(message.chat.id, text, reply_markup=back_kb("back_to_main"))
        user_states[message.from_user.id] = {'action': 'support_message'}

    @bot.message_handler(func=lambda m: m.text == "🏠 Asosiy menyu")
    def back_to_main_handler(message: types.Message):
        user_states.pop(message.from_user.id, None)
        is_admin = message.from_user.id == Config.ADMIN_ID
        bot.send_message(message.chat.id, "🏠 Asosiy menyu", reply_markup=main_menu_kb(is_admin))

    @bot.callback_query_handler(func=lambda call: call.data.startswith('profile:'))
    def profile_callback(call: types.CallbackQuery):
        try:
            action = call.data.split(':')[1]
            
            if action == 'topup':
                text = "💰 Balans to'ldirish\n\nSummani tanlang:"
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=balance_topup_kb())
            
            elif action == 'orders':
                orders = get_user_orders(call.from_user.id, limit=10)
                if orders:
                    text = "📋 Buyurtmalaringiz:\n\n"
                    for order in orders[:5]:
                        st = {'pending':'⏳','paid':'💸','confirmed':'✅','cancelled':'❌'}
                        text += f"{st.get(order['status'],'❓')} #{order['id']} - {format_money(order['total_sum'])} so'm\n"
                else:
                    text = "📋 Buyurtmalar yo'q."
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
            
            elif action == 'transactions':
                txs = get_user_transactions(call.from_user.id, limit=10)
                if txs:
                    text = "📊 Tranzaksiyalar:\n\n"
                    for tx in txs[:5]:
                        sign = '+' if tx['amount'] > 0 else ''
                        text += f"{sign}{tx['amount']} ⭐ - {tx['description']}\n"
                else:
                    text = "📊 Tranzaksiyalar yo'q."
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
            
            elif action == 'referral':
                stats = ReferralService.get_referral_stats(call.from_user.id)
                bot_info = bot.get_me()
                ref_link = generate_referral_link(bot_info.username, stats['referral_code'])
                text = f"🔗 REFERAL\n\nTaklif: {stats['total_referrals']}\nTopilgan: {stats['total_earned']} ⭐\n\n{ref_link}"
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=referral_kb(ref_link))
            
            elif action == 'vip':
                settings = get_settings()
                text = f"👑 VIP\n\nChegirma: {settings['vip_discount']}%\n\nPaket tanlang:"
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=vip_packages_kb(settings['vip_prices'], settings['star_price']))
            
            elif action == 'back':
                user = get_user(call.from_user.id)
                settings = get_settings()
                ref_stats = ReferralService.get_referral_stats(user['user_id'])
                user['total_referrals'] = ref_stats.get('total_referrals', 0)
                text = generate_user_profile_text(user, settings)
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=profile_kb(is_vip_active(user)))
        except Exception as e:
            logger.error(f"profile_callback: {e}")

    @bot.callback_query_handler(func=lambda call: call.data.startswith('topup:'))
    def topup_callback(call: types.CallbackQuery):
        try:
            data = call.data.split(':')[1]
            
            if data == 'custom':
                bot.answer_callback_query(call.id, "Summani kiriting")
                bot.send_message(call.message.chat.id, "💰 Summani kiriting (so'mda):", reply_markup=back_kb("profile:back"))
                user_states[call.from_user.id] = {'action': 'topup_custom_sum'}
                return
            
            stars = int(data)
            settings = get_settings()
            order_id, msg = OrderService.create_balance_topup_order(call.from_user.id, stars, settings)
            
            if order_id:
                order = get_order(order_id)
                text = f"💰 Balans #{order_id}\n\n{generate_order_text(order)}\n\n💳 Karta: {Config.CARD_NUMBER}\n\n📸 Chek yuboring!"
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
                OrderService.set_payment_method(order_id, 'card')
                user_states[call.from_user.id] = {'action': 'upload_payment_proof', 'order_id': order_id}
            else:
                bot.answer_callback_query(call.id, msg, show_alert=True)
        except Exception as e:
            logger.error(f"topup_callback: {e}")

    @bot.callback_query_handler(func=lambda call: call.data.startswith('qty:'))
    def quantity_callback(call: types.CallbackQuery):
        try:
            data = call.data.split(':')[1]
            settings = get_settings()
            state = user_states.get(call.from_user.id, {})
            action = state.get('action', 'profile_stars')
            
            if data == 'custom':
                bot.answer_callback_query(call.id, "Miqdorni kiriting")
                bot.send_message(call.message.chat.id, "💎 Miqdorni kiriting:", reply_markup=back_kb("back_to_main"))
                user_states[call.from_user.id] = {'action': f'{action}_custom', 'order_type': action.replace('_stars', '')}
                return
            
            amount = int(data)
            order_type = action.replace('_stars', '')
            order_id, msg = OrderService.create_stars_order(call.from_user.id, order_type, amount, settings)
            
            if not order_id:
                bot.answer_callback_query(call.id, msg, show_alert=True)
                return
            
            user = get_user(call.from_user.id)
            has_balance = user['balance'] >= amount
            order = get_order(order_id)
            text = f"✅ Buyurtma #{order_id}\n\n{generate_order_text(order, user)}\n\n💳 To'lov:"
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id, reply_markup=payment_method_kb(has_balance, amount))
            user_states[call.from_user.id] = {'action': 'select_payment', 'order_id': order_id}
        except Exception as e:
            logger.error(f"quantity_callback: {e}")

    @bot.callback_query_handler(func=lambda call: call.data.startswith('gift:'))
    def gift_callback(call: types.CallbackQuery):
        try:
            gift_key = call.data.split(':')[1]
            settings = get_settings()
            gift_name = DefaultSettings.GIFT_NAMES.get(gift_key, 'Gift')
            gift_price = settings['gift_prices'].get(gift_key, 50)
            
            text = f"🎁 {gift_name}\nNarx: {gift_price} ⭐\n\nKimga jo'natmoqchisiz?\n\nUsername (@username) yoki ID kiriting:"
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
            user_states[call.from_user.id] = {'action': 'gift_recipient', 'gift_key': gift_key}
        except Exception as e:
            logger.error(f"gift_callback: {e}")

    @bot.callback_query_handler(func=lambda call: call.data.startswith('vip:'))
    def vip_callback(call: types.CallbackQuery):
        try:
            duration_key = call.data.split(':')[1]
            
            if duration_key == 'info':
                settings = get_settings()
                bot.answer_callback_query(call.id, f"VIP chegirma: {settings['vip_discount']}%", show_alert=True)
                return
            
            settings = get_settings()
            order_id, msg = OrderService.create_vip_order(call.from_user.id, duration_key, settings)
            
            if not order_id:
                bot.answer_callback_query(call.id, msg, show_alert=True)
                return
            
            order = get_order(order_id)
            text = f"👑 VIP #{order_id}\n\n{generate_order_text(order)}\n\n💳 Karta: {Config.CARD_NUMBER}\n\n📸 Chek:"
            bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
            OrderService.set_payment_method(order_id, 'card')
            user_states[call.from_user.id] = {'action': 'upload_payment_proof', 'order_id': order_id}
        except Exception as e:
            logger.error(f"vip_callback: {e}")

    @bot.callback_query_handler(func=lambda call: call.data.startswith('pay:'))
    def payment_method_callback(call: types.CallbackQuery):
        try:
            method = call.data.split(':')[1]
            state = user_states.get(call.from_user.id, {})
            order_id = state.get('order_id')
            
            if not order_id:
                bot.answer_callback_query(call.id, "Buyurtma topilmadi!")
                return
            
            success = OrderService.set_payment_method(order_id, method)
            if not success:
                bot.answer_callback_query(call.id, "Xatolik!", show_alert=True)
                return
            
            if method == 'balance':
                success, msg = OrderService.process_balance_payment(order_id)
                if success:
                    bot.edit_message_text(f"✅ {msg}\n\nID: #{order_id}", call.message.chat.id, call.message.message_id)
                    user_states.pop(call.from_user.id, None)
                else:
                    bot.answer_callback_query(call.id, msg, show_alert=True)
            elif method == 'card':
                text = f"💳 Karta: {Config.CARD_NUMBER}\n\n📸 Chek yuboring!"
                bot.edit_message_text(text, call.message.chat.id, call.message.message_id)
                user_states[call.from_user.id] = {'action': 'upload_payment_proof', 'order_id': order_id}
        except Exception as e:
            logger.error(f"payment_method: {e}")

    @bot.callback_query_handler(func=lambda call: call.data == 'back_to_main')
    def back_to_main_callback(call: types.CallbackQuery):
        try:
            bot.delete_message(call.message.chat.id, call.message.message_id)
            user_states.pop(call.from_user.id, None)
            is_admin = call.from_user.id == Config.ADMIN_ID
            bot.send_message(call.message.chat.id, "🏠 Asosiy menyu", reply_markup=main_menu_kb(is_admin))
        except Exception as e:
            logger.error(f"back_to_main_callback: {e}")

    @bot.message_handler(content_types=['photo', 'document'])
    def payment_proof_handler(message: types.Message):
        try:
            state = user_states.get(message.from_user.id, {})
            if state.get('action') != 'upload_payment_proof':
                return
            
            order_id = state.get('order_id')
            if not order_id:
                return
            
            success, msg = OrderService.attach_payment_proof(order_id, message.message_id)
            
            if success:
                bot.reply_to(message, f"✅ {msg}\n\nID: #{order_id}\n⏳ 5-30 daqiqa")
                
                try:
                    forwarded = bot.forward_message(Config.ADMIN_ID, message.chat.id, message.message_id)
                    order = get_order(order_id)
                    username = message.from_user.username or "Noma'lum"
                    admin_text = f"💸 Chek!\n\nID: #{order_id}\nUser: @{username}\nSumma: {format_money(order['total_sum'])}\n\n/confirm {order_id}"
                    bot.send_message(Config.ADMIN_ID, admin_text, reply_to_message_id=forwarded.message_id)
                except Exception as e:
                    logger.error(f"Admin msg: {e}")
                
                user_states.pop(message.from_user.id, None)
            else:
                bot.reply_to(message, f"❌ {msg}")
        except Exception as e:
            logger.error(f"payment_proof: {e}")

    @bot.message_handler(func=lambda m: True, content_types=['text'])
    def text_message_handler(message: types.Message):
        try:
            state = user_states.get(message.from_user.id, {})
            action = state.get('action', '')
            
            if action.endswith('_custom'):
                from utils import validate_amount
                settings = get_settings()
                amount = validate_amount(message.text, min_val=1, max_val=100000)
                
                if not amount:
                    bot.reply_to(message, "❗ Raqam kiriting!")
                    return
                
                order_type = state.get('order_type', 'profile')
                min_val = settings['min_stars'] if order_type == 'profile' else settings['post_min']
                
                if amount < min_val:
                    bot.reply_to(message, f"❗ Minimal: {min_val}")
                    return
                
                order_id, msg = OrderService.create_stars_order(message.from_user.id, order_type, amount, settings)
                
                if order_id:
                    user = get_user(message.from_user.id)
                    order = get_order(order_id)
                    has_balance = user['balance'] >= amount
                    text = f"✅ #{order_id}\n\n{generate_order_text(order, user)}\n\n💳 To'lov:"
                    bot.send_message(message.chat.id, text, reply_markup=payment_method_kb(has_balance, amount))
                    user_states[message.from_user.id] = {'action': 'select_payment', 'order_id': order_id}
                else:
                    bot.reply_to(message, f"❌ {msg}")
            
            elif action == 'topup_custom_sum':
                try:
                    amount_sum = int(message.text.replace(' ', '').replace(',', ''))
                except:
                    bot.reply_to(message, "❗ Raqam kiriting!")
                    return
                
                if amount_sum < 10000:
                    bot.reply_to(message, "❗ Min: 10,000 so'm")
                    return
                
                if amount_sum > 10000000:
                    bot.reply_to(message, "❗ Max: 10,000,000 so'm")
                    return
                
                settings = get_settings()
                stars = amount_sum // settings['star_price']
                
                if stars < 1:
                    bot.reply_to(message, "❗ Kam summa!")
                    return
                
                order_id, msg = OrderService.create_balance_topup_order(message.from_user.id, stars, settings)
                
                if order_id:
                    text = f"💰 Balans #{order_id}\n\nSumma: {format_money(amount_sum)} so'm\nStars: {stars} ⭐\n\n💳 Karta: {Config.CARD_NUMBER}\n\n📸 Chek:"
                    bot.send_message(message.chat.id, text)
                    OrderService.set_payment_method(order_id, 'card')
                    user_states[message.from_user.id] = {'action': 'upload_payment_proof', 'order_id': order_id}
                else:
                    bot.reply_to(message, f"❌ {msg}")
            
            elif action == 'gift_recipient':
                gift_key = state.get('gift_key')
                if not gift_key:
                    bot.reply_to(message, "❌ Xato!")
                    return
                
                recipient_text = message.text.strip()
                recipient_id = None
                
                if recipient_text.startswith('@'):
                    username = recipient_text[1:]
                    from database import get_all_users
                    all_users = get_all_users(limit=10000)
                    for u in all_users:
                        if u.get('username') and u['username'].lower() == username.lower():
                            recipient_id = u['user_id']
                            break
                    
                    if not recipient_id:
                        bot.reply_to(message, "❌ Topilmadi!")
                        return
                else:
                    try:
                        recipient_id = int(recipient_text)
                        if not get_user(recipient_id):
                            bot.reply_to(message, "❌ ID topilmadi!")
                            return
                    except:
                        bot.reply_to(message, "❌ Format: @username yoki ID")
                        return
                
                if recipient_id == message.from_user.id:
                    bot.reply_to(message, "❌ O'zingizga jo'natib bo'lmaydi!")
                    return
                
                settings = get_settings()
                order_id, msg = OrderService.create_gift_order(message.from_user.id, gift_key, settings)
                
                if order_id:
                    update_order(order_id, detail=f"{gift_key}|{recipient_id}")
                    user = get_user(message.from_user.id)
                    order = get_order(order_id)
                    has_balance = user['balance'] >= order['amount']
                    recipient_user = get_user(recipient_id)
                    recipient_name = f"@{recipient_user['username']}" if recipient_user.get('username') else recipient_user['full_name']
                    
                    text = f"🎁 Gift #{order_id}\n\nKim: {recipient_name}\n\n{generate_order_text(order, user)}\n\n💳 To'lov:"
                    bot.send_message(message.chat.id, text, reply_markup=payment_method_kb(has_balance, order['amount']))
                    user_states[message.from_user.id] = {'action': 'select_payment', 'order_id': order_id}
                else:
                    bot.reply_to(message, f"❌ {msg}")
            
            elif action == 'support_message':
                from database import create_ticket, add_ticket_message
                ticket_id = create_ticket(message.from_user.id)
                
                if ticket_id:
                    add_ticket_message(ticket_id, message.from_user.id, message.text, is_admin=False)
                    bot.reply_to(message, "✅ Yuborildi!")
                    
                    try:
                        username = message.from_user.username or "Noma'lum"
                        admin_text = f"📬 Murojaat #{ticket_id}\n\n@{username}\n\n{message.text}\n\n/reply {ticket_id}"
                        bot.send_message(Config.ADMIN_ID, admin_text)
                    except:
                        pass
                    
                    user_states.pop(message.from_user.id, None)
                else:
                    bot.reply_to(message, "❌ Xato!")
            
            else:
                bot.send_message(message.chat.id, "❗ Menyudan foydalaning.", reply_markup=main_menu_kb(message.from_user.id == Config.ADMIN_ID))
        except Exception as e:
            logger.error(f"text_handler: {e}")