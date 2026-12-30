"""Buttons carry only short-lived, binding-specific action identifiers."""
from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K
from telegram.error import BadRequest
import re
import asyncio
from io import BytesIO
from pathlib import Path
from PIL import Image

def card_image(path):
    root=Path.home()/"domains"/"zapplus.ru"
    folder=root/("vehicle-data/media" if "?" in path else "public_html/media")
    file=folder/re.split(r"[/=]",path)[-1]
    if file.is_symlink() or file.stat().st_size>10000000:
        raise ValueError()
    with Image.open(file) as im:
        if im.width*im.height>20000000:
            raise ValueError()
        im.thumbnail((1280,1280))
        data=BytesIO()
        im.convert("RGB").save(data,"JPEG",quality=90)
        return data.getvalue()


async def show(update,ctx,rpc,**args):
    msg=update.effective_message
    result=await rpc("store",tg=update.effective_user.id,**args)
    buttons=[[B(title,url=v) if v.startswith(("https://zapplus.ru/","https://admin.zapplus.ru/tools/shop.php?")) else B(title,callback_data=v)
              for title,v in row] for row in result["rows"]]
    buttons.append([B("← Назад",callback_data="zp:back"),B("🏠 Главное меню",callback_data="zp:home")])
    keyboard=K(buttons)
    state=ctx.user_data["shop"]
    if result.get("prompt"):
        state["prompt"]=result["prompt"]
    text=result["text"]
    path=result.get("image","")
    if re.fullmatch(r"/(?:vehicles\.php\?photo=|media/)[a-zA-Z0-9_-]+\.webp",path):
        try:
            image=await asyncio.to_thread(card_image,path)
            await msg.reply_photo(image,caption=text if len(text)<=500 else None,
                                  reply_markup=keyboard if len(text)<=500 else None,protect_content=True)
            if len(text)<=500:
                return
        except (BadRequest, OSError, ValueError, Image.DecompressionBombError):
            pass
    split_message=len(text)>1950
    while len(text)>1950:
        end=text.rfind("\n",0,1950)
        if end<1:
            end=1950
        await msg.reply_text(text[:end],protect_content=True,disable_web_page_preview=True)
        text=text[end:].lstrip()
    if result.get("photo") and len(text)<950:
        try:
            await msg.reply_photo("https://zapplus.ru/media/"+result["photo"]+".webp",caption=text,reply_markup=keyboard)
            return
        except BadRequest:
            pass
    if update.callback_query and msg.text and "image" not in result and not split_message:
        try:
            await msg.edit_text(text,reply_markup=keyboard,disable_web_page_preview=True)
            return
        except BadRequest as e:
            if "not modified" in str(e).lower():
                return
    await msg.reply_text(text,reply_markup=keyboard,disable_web_page_preview=True,protect_content="image" in result)

def unsafe(value):
    return not 2<=len(value)<=500 or bool(re.search(
        r"[@+:<>{}/\\]|https?|www|\d(?:\D*\d){6}|[a-zа-я0-9]{17}|[а-яa-z]\s*\d{3}\s*[а-яa-z]{2}|\b(фио|телефон|адрес|улица|паспорт|меня зовут|почта|госномер|вин|vin)\b",value,re.I))
