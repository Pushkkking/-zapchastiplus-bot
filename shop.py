"""Public shop navigation inside the existing PTB application."""
import asyncio
import json
import os
import re
import time
from urllib.parse import quote

from telegram import InlineKeyboardButton as B, InlineKeyboardMarkup as K, ReplyKeyboardMarkup
from telegram.ext import ApplicationHandlerStop, TypeHandler
from telegram import Update
from config import OWNER_ID

BASE = "https://zapplus.ru"
BRIDGE = os.getenv("ZAP_BRIDGE", "/home/pushkkking/domains/zapplus.ru/telegram/bridge.php")
from interface import show, unsafe
LABELS = dict(bonus="💳 Мои бонусы", pick="🔍 Подобрать запчасти", search="🔎 Поиск по артикулу",
              catalog="🛍 Каталог",basket="🛒 Корзина",garage="🚗 Мой гараж",orders="📦 Мои заказы",
              requests="📋 Мои заявки",favorites="❤️ Избранное",manager="💬 Написать менеджеру",
              contacts="📍 Контакты",profile="👤 Личный кабинет",settings="⚙️ Настройки")
HOME = "🏠 Главное меню"
PICK = dict(vin="По VIN", car="По автомобилю", text="По описанию",
            photo="По фотографии", garage="Из гаража", manager="Помощь менеджера")


async def rpc(op, **payload):
    proc = await asyncio.create_subprocess_exec(
        os.getenv("ZAP_PHP", "php"), BRIDGE, stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        out, _ = await asyncio.wait_for(proc.communicate(json.dumps(dict(op=op, **payload)).encode()), 35)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise
    data = json.loads(out)
    if not data["ok"]:
        raise RuntimeError("bridge")
    return data["result"]


def link(key, value=""):
    return BASE + "/account.php?src=tg&to=" + key + "&v=" + quote(str(value), safe="")


def nav(rows):
    return K(rows + [[B("← Назад", callback_data="zp:back"), B(HOME, callback_data="zp:home")]])


async def results(msg, state, messages,tg):
    q = state["query"]
    data = await rpc("search", **q)
    if not data or not data["total"]:
        return await msg.reply_text(messages.get("miss") or "Артикул не найден.", reply_markup=nav([[B("Оставить заявку", url=link("pick", "text"))]]))
    if len(data["brands"]) > 1 and "brand" not in q:
        state["brands"] = data["brands"]
        return await msg.reply_text("Выберите производителя", reply_markup=nav(
            [[B(str(b) or "Без марки", callback_data=f"zp:brand:{i}")] for i,b in enumerate(state["brands"][:90])]))
    state["rows"] = data["rows"]
    for i, p in enumerate(data["rows"]):
        days = p["days"]
        available = "В наличии" if p["stock"] > 0 else ("Под заказ" if days is not None else "Нет в наличии")
        price = f'{p["price"]/100:,.2f} ₽'.replace(",", " ") if p["price"] else "Цена уточняется"
        text = f'{p["brand"]} {p["article"]}\n{p["name"][:380]}\n💰 {price}\n📦 {available}'
        if days is None and p.get("termText"):
            text += "\n🚚 "+p["termText"]
        if days is not None:
            text += f"\n🚚 Срок поставки, дней — {days}"
        rows = [[B("Посмотреть товар", url=link("item", p["id"]))]]
        if p["analog"]:
            rows.append([B("Посмотреть аналоги", callback_data=f"zp:alt:{i}")])
        if p["stock"] > 0 and p["price"]:
            product=await rpc("store",tg=tg,section="product",id=p["id"])
            rows.extend([[B(t,url=v) if v.startswith("https://") else B(t,callback_data=v) for t,v in row] for row in product["rows"]])
        else:
            rows.append([B("Оставить заявку",url=link("pick","text"))])
        rows.append([B("Задать вопрос",callback_data="zp:manager")])
        if p["photo"]:
            try:
                await msg.reply_photo(BASE+"/media/"+p["photo"]+".webp", caption=text, reply_markup=K(rows))
                continue
            except Exception:
                pass
        await msg.reply_text(text, reply_markup=K(rows))
    paging = []
    if q["page"]:
        paging.append(B("←", callback_data="zp:prev"))
    if (q["page"]+1)*3 < data["total"]:
        paging.append(B("→", callback_data="zp:next"))
    await msg.reply_text(f'Найдено: {data["total"]} · Страница {q["page"]+1}',
        reply_markup=nav(( [paging] if paging else [])+[[B("По цене", callback_data="zp:price"), B("По сроку", callback_data="zp:days")]]))


async def handle(update, context):
    msg, user = update.effective_message, update.effective_user
    if not msg or not user or update.effective_chat.type != "private":
        raise ApplicationHandlerStop
    cb = update.callback_query
    raw = (msg.text or "").strip() if not cb else ""
    state = context.user_data.setdefault("shop", {})
    if state.get("expires", 0) < time.monotonic():
        state.clear()
    if user.id == OWNER_ID and raw in ("/admin","⚙️ Управление магазином"):
        state.clear()
        try:
            await show(update,context,rpc,section="dispatch")
        except Exception:
            await msg.reply_text("Управление временно недоступно. Проверьте связь с сайтом.")

        raise ApplicationHandlerStop
    try:
        cfg = await rpc("menu")
        messages = cfg.get("messages") or {}
        labels = {k:(cfg.get("labels") or {}).get(k,v) for k,v in LABELS.items() if k not in cfg.get("off",[])}
        action = next((k for k,v in labels.items() if v==raw), "")
        if action: state.clear()
        if raw in ("/link","/settings"): action="settings"
        if raw=="/start" or raw==HOME: state.clear()
        cmd = ""
        if cb:
            await cb.answer()
            cmd = cb.data or ""
            if cmd.startswith("own:"):
                if user.id==OWNER_ID and re.fullmatch(r"own:\d{1,12}",cmd):
                    state.clear()
                    await show(update,context,rpc,section="dispatch",number=int(cmd[4:]))
                raise ApplicationHandlerStop
            if cmd=="zp:dispatch" and user.id==OWNER_ID:
                cmd,action="","dispatch"
            if cmd=="zp:bonus": cmd,action="","bonus"
            if cmd=="zp:manager" and "manager" in labels:
                cmd,action="","manager"
        if cmd.startswith("s:") or action in ("bonus","dispatch","pick","basket","garage","orders","favorites","manager","requests","profile","settings"):
            state.clear()
            state["expires"]=time.monotonic()+900
            await show(update,context,rpc,**({"key":cmd[2:]} if cmd else {"section":action}))
            if action:
                await rpc("stat",key=action)
        elif state.get("prompt") and not cb and not action and not raw.startswith("/") and raw!=HOME:
            if unsafe(raw) and not (user.id==OWNER_ID and re.fullmatch(r"(?:[0-9]{1,7}|[0-9]{1,7}(?:[.,][0-9]{1,2})? [0-9]{1,3} [0-9]{1,3}|[0-9.]{10} [0-9.]{10})",raw)) and not (user.id==OWNER_ID and re.fullmatch(r"\d{2}\.\d{2}\.\d{4}",raw)):
                await msg.reply_text("Отправьте только текст без личных данных. Для контактов, VIN и фотографий используйте сайт.",reply_markup=nav([[B("Защищённая форма",url=link("pick","manager"))]]))
            else:
                await show(update,context,rpc,key=state.pop("prompt"),text=raw)
        elif cmd.startswith(("zp:yes:", "zp:no:")):
            ok = await rpc("confirm" if cmd.startswith("zp:yes:") else "decline", tg=user.id, value=cmd.split(":")[2])
            await cb.edit_message_text(f"Введите код {ok} в настройках того же браузера. Не сообщайте его другим." if ok else "Связь не установлена.")
        elif raw.startswith("/start zp_"):
            nonce = await rpc("claim", value=raw[10:], tg=user.id)
            if nonce:
                await msg.reply_text("Подтвердите привязку только если вы начали её на сайте.", reply_markup=K([[
                    B("Подтвердить",callback_data="zp:yes:"+nonce), B("Отмена",callback_data="zp:no:"+nonce)]]))
            else:
                await msg.reply_text("Код недействителен.")
        elif action=="pick":
            await msg.reply_text(messages.get("pick") or "Как подобрать запчасти? Данные вводите только на сайте.",reply_markup=nav(
                [[B(v,url=link("pick",k))] for k,v in PICK.items()]))
        elif action=="contacts":
            data=await rpc("contacts")
            buttons=[[B("Позвонить",url=BASE+"/contacts.html")],[B("Построить маршрут",url=data["links"].get("2gis.ru",BASE+"/contacts.html"))],
                     [B("Написать менеджеру",callback_data="zp:manager")],[B("Перейти на сайт",url=BASE)]]
            buttons.extend([B(k,url=v)] for k,v in data["links"].items() if k!="2gis.ru")
            await msg.reply_text("\n".join(data["lines"]) or "Контакты",reply_markup=nav(buttons))
        elif action=="search" or cmd=="zp:back" and state.get("search") and "search" in labels:
            state.clear()
            state["search"]=True
            state["expires"]=time.monotonic()+600
            await msg.reply_text(messages.get("search") or "Введите только артикул. VIN, фотографии и контакты оставьте на сайте.",reply_markup=nav([[B("Поиск по VIN",url=link("pick","vin"))]]))
        elif action:
            state.clear()
            url=link("pick","manager") if action=="manager" else link(action)
            await msg.reply_text(labels[action],reply_markup=nav([[B("Открыть на zapplus.ru",url=url)]]))
        elif state.get("search") and "search" in labels and raw!=HOME and not raw.startswith("/") and cmd not in ("zp:home","zp:back"):
            if not cb:
                sku=re.sub(r"[\s.‐‑-]","",raw.upper())
                if len(sku)==17 or re.fullmatch(r"[АВЕКМНОРСТУХABEKMHOPCTYX]\d{3}[АВЕКМНОРСТУХABEKMHOPCTYX]{2}\d{2,3}",sku) or re.fullmatch(r"[78][0-9]{10}",sku) or not re.fullmatch(r"[A-Za-zА-Яа-я0-9./‐‑ -]{2,64}",raw):
                    await msg.reply_text("Для VIN и описания откройте защищённую форму.",reply_markup=nav([[B("Подбор",url=link("pick","vin"))]]))
                    raise ApplicationHandlerStop
                state["query"]={"sku":raw,"page":0}
            elif cmd.startswith("zp:brand:"):
                state["query"]["brand"]=state["brands"][int(cmd.split(":")[2])]
            elif cmd.startswith("zp:alt:"):
                await msg.reply_text("Возможные аналоги · совместимость требует проверки\n"+state["rows"][int(cmd.split(":")[2])]["analog"],reply_markup=nav([]))
                raise ApplicationHandlerStop
            elif cmd in ("zp:price","zp:days"):
                state["query"].update(sort=cmd[3:],page=0)
            elif cmd in ("zp:next","zp:prev"):
                state["query"]["page"]=max(0,state["query"]["page"]+(1 if cmd=="zp:next" else -1))
            await results(msg,state,messages,user.id)
        else:
            state.clear()
            keys=list(labels.values()) + (["⚙️ Управление магазином"] if user.id==OWNER_ID else [])
            await msg.reply_text(cfg.get("welcome") or "Запчасти+ | Территория автозапчастей\nВыберите раздел. Личные данные указывайте только на сайте.",
                reply_markup=ReplyKeyboardMarkup([keys[i:i+2] for i in range(0,len(keys),2)]+[[HOME]],resize_keyboard=True))
        if action in ("contacts","catalog","search"):
            await rpc("stat",key=action)
    except ApplicationHandlerStop:
        raise
    except Exception:
        try:
            await rpc("critical")
        except Exception:
            pass
        await msg.reply_text("Раздел временно недоступен. Перейдите на https://zapplus.ru")
    raise ApplicationHandlerStop


async def tick(context):
    try:
        await rpc("tick",owner=str(OWNER_ID),token=context.bot.token)
    except Exception:
        return


async def report_error(update, context):
    # Never log the update, chat, exception URL or token.
    try:
        await rpc("critical")
    except Exception:
        pass


def install(app):
    app.add_error_handler(report_error)
    app.add_handler(TypeHandler(Update,handle),group=-1)
    if app.job_queue:
        app.job_queue.run_repeating(tick,interval=20,first=5,job_kwargs={"max_instances":1,"coalesce":True})
