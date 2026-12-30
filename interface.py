"""Buttons carry only short-lived, binding-specific action identifiers."""
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
from telegram.error import BadRequest
import re

async def show(update,ctx,rpc,**args):
    msg=update.effective_message
    result=await rpc("store",tg=update.effective_user.id,**args)
    buttons=[[B(title,url=v) if v.startswith("https://zapplus.ru/") else B(title,callback_data=v)
              for title,v in row] for row in result["rows"]]
    buttons.append([B("← Назад",callback_data="zp:back"),B("🏠 Главное меню",callback_data="zp:home")])
    keyboard=K(buttons)
    state=ctx.user_data["shop"]
    if result.get("prompt"):
        state["prompt"]=result["prompt"]
    text=result["text"]
    if result.get("photo") and len(text)<950:
        try:
            await msg.reply_photo("https://zapplus.ru/media/"+result["photo"]+".webp",caption=text,reply_markup=keyboard)
            return
        except BadRequest:
            pass
    if update.callback_query and msg.text:
        try:
            await msg.edit_text(text,reply_markup=keyboard,disable_web_page_preview=True)
            return
        except BadRequest as e:
            if "not modified" in str(e).lower():
                return
    await msg.reply_text(text,reply_markup=keyboard,disable_web_page_preview=True)

def unsafe(value):
    return not 2<=len(value)<=500 or bool(re.search(
        r"[@+:<>{}/\\]|https?|www|\d(?:\D*\d){6}|[a-zа-я0-9]{17}|[а-яa-z]\s*\d{3}\s*[а-яa-z]{2}|\b(фио|телефон|адрес|улица|паспорт|меня зовут|почта|госномер|вин|vin)\b|\b[А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+\s+[А-ЯЁ][а-яё]+",value,re.I))
