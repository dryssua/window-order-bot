import asyncio
import logging
import openai
import re

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyKeyboardRemove
from aiogram.exceptions import TelegramAPIError

from app.bot import ui
from app.bot.edits import apply_value
from app.db import get_connection
from app.extractor import extract_order
from app.schemas import OrderDraft
from app.text_normalizer import normalize_text
from app.validator import blocking, validate_draft
from app.config import MANAGER_CHAT_ID
from app.orders import get_customer_phone, save_order
from app.pricing import format_byn

logger = logging.getLogger(__name__)
router = Router()


class OrderFlow(StatesGroup):
    waiting_value = State()
    confirming = State()
    waiting_phone = State()

async def load_draft(state: FSMContext) -> OrderDraft:
    data = await state.get_data()
    return OrderDraft.model_validate_json(data["draft"])


async def advance(message: Message, state: FSMContext) -> None:
    """Проверяет заявку: задаёт следующий вопрос или показывает сводку."""
    data = await state.get_data()
    draft = OrderDraft.model_validate_json(data["draft"])
    user_set = set(data.get("user_set", []))

    conn = get_connection()
    try:
        issues = validate_draft(draft, conn, data["source_text"])
        # то, что клиент уже выбрал сам, повторно не проверяем по тексту
        issues = [i for i in issues
                  if not (i.kind == "check" and f"{i.item_index}:{i.field}" in user_set)]
        names = ui.load_names(conn)
        todo = blocking(issues)
        summary = None if todo else ui.build_summary(draft, issues, names, conn)
    finally:
        conn.close()

    if todo:
        issue = todo[0]
        if issue.item_index < 0:               # в сообщении нет заказа
            await state.clear()
            await message.answer(issue.message)
            return
        reason = issue.message if issue.kind == "invalid" else None
        await state.set_state(OrderFlow.waiting_value)
        await state.update_data(asking=[issue.item_index, issue.field])
        await message.answer(
            ui.question_text(issue.item_index, issue.field, reason),
            reply_markup=ui.question_keyboard(draft, issue.item_index, issue.field, names),
        )
        return

    await state.set_state(OrderFlow.confirming)
    await message.answer(summary, reply_markup=ui.confirm_keyboard())


async def commit(message: Message, state: FSMContext,
                 draft: OrderDraft, idx: int, field: str) -> None:
    data = await state.get_data()
    user_set = set(data.get("user_set", []))
    user_set.add(f"{idx}:{field}")
    await state.update_data(draft=draft.model_dump_json(), user_set=sorted(user_set))
    await advance(message, state)


# --- Команды ---------------------------------------------------------------

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "Здравствуйте! Напишите, какие окна или двери вам нужны.\n"
        "Например: «2 окна 1200 на 1000, поворотно-откидные, белые, "
        "доставка в Могилёв в пятницу».\n\n"
        "/cancel отменяет текущую заявку.", reply_markup=ReplyKeyboardRemove()
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("Заявка отменена. Можете написать новую.", reply_markup=ReplyKeyboardRemove())

@router.message(Command("id"))
async def cmd_id(message: Message):
    await message.answer(f"chat_id: {message.chat.id}")

# --- Новая заявка ----------------------------------------------------------

@router.message(StateFilter(None), F.text)
async def new_order(message: Message, state: FSMContext):
    notice = await message.answer("Разбираю заявку…")   # клиент сразу видит, что бот работает
    try:
        draft = await asyncio.wait_for(
            asyncio.to_thread(extract_order, message.text), timeout=90
        )
    except (openai.APIConnectionError, asyncio.TimeoutError):
        logger.exception("Сервис LLM недоступен")
        await notice.edit_text("Сервис разбора заявок сейчас недоступен. "
                               "Попробуйте позже.")
        return
    except Exception:
        logger.exception("Не удалось разобрать заявку")
        await notice.edit_text("Не получилось разобрать сообщение. "
                               "Попробуйте переформулировать.")
        return

    await notice.delete()
    await state.update_data(
        draft=draft.model_dump_json(),
        source_text=normalize_text(message.text),
        raw_text=message.text,
        user_set=[],
    )
    await advance(message, state)


# --- Ответы на вопросы -----------------------------------------------------

@router.message(OrderFlow.waiting_value, F.text)
async def on_text_answer(message: Message, state: FSMContext):
    data = await state.get_data()
    idx, field = data["asking"]
    if field not in ui.TEXT_FIELDS:
        await message.answer("Выберите вариант кнопкой под вопросом или отправьте /cancel.")
        return
    draft = await load_draft(state)
    if not apply_value(draft, idx, field, message.text):
        await message.answer("Не понял число. Напишите, например: 1200 или 120 см.")
        return
    await commit(message, state, draft, idx, field)


@router.callback_query(OrderFlow.waiting_value, F.data.startswith("set:"))
async def on_choice(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    _, idx, field, value = cb.data.split(":", 3)
    draft = await load_draft(state)
    if not apply_value(draft, int(idx), field, value):
        await cb.message.answer("Не удалось применить выбор. Попробуйте ещё раз.")
        return
    await cb.message.edit_reply_markup(reply_markup=None)
    await commit(cb.message, state, draft, int(idx), field)


# --- Сводка: подтвердить / изменить / отмена -------------------------------

@router.message(OrderFlow.confirming, F.text)
async def text_while_confirming(message: Message):
    await message.answer("Нажмите одну из кнопок под заказом или отправьте /cancel.")


# @router.callback_query(OrderFlow.confirming, F.data == "confirm")
# async def on_confirm(cb: CallbackQuery, state: FSMContext):
#     await cb.answer()
#     await cb.message.edit_reply_markup(reply_markup=None)
#     # TODO шаг 6: сохранить заказ в БД и уведомить менеджера
#     await cb.message.answer("✅ Заявка подтверждена. "
#                             "(Пока она нигде не сохраняется: запись в БД будет в шаге 6.)")
#     await state.clear()


@router.callback_query(OrderFlow.confirming, F.data == "edit")
async def on_edit(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    draft = await load_draft(state)
    await cb.message.answer("Что изменить?", reply_markup=ui.edit_keyboard(draft))


@router.callback_query(StateFilter(OrderFlow.confirming, OrderFlow.waiting_value),
                       F.data.startswith("edit:"))
async def on_edit_field(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    _, idx, field = cb.data.split(":")
    idx = int(idx)
    draft = await load_draft(state)
    if idx >= len(draft.items) or field not in ui.PROMPTS:
        return
    conn = get_connection()
    try:
        names = ui.load_names(conn)
    finally:
        conn.close()
    await state.set_state(OrderFlow.waiting_value)
    await state.update_data(asking=[idx, field])
    await cb.message.answer(ui.question_text(idx, field),
                            reply_markup=ui.question_keyboard(draft, idx, field, names))


@router.callback_query(StateFilter(OrderFlow.confirming, OrderFlow.waiting_value),
                       F.data == "back")
async def on_back(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    await advance(cb.message, state)


@router.callback_query(F.data == "cancel")
async def on_cancel(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)
    await state.clear()
    await cb.message.answer("Заявка отменена. Можете написать новую.")

PHONE_RE = re.compile(r"^\+?[\d\s()\-]{7,20}$")
async def notify_manager(bot: Bot, order_id: int, total: int, user,
                         phone: str | None, draft: OrderDraft, raw_text: str | None) -> None:
    if not MANAGER_CHAT_ID:
        logger.warning("MANAGER_CHAT_ID не задан: заказ №%s без уведомления", order_id)
        return

    conn = get_connection()
    try:
        names = ui.load_names(conn)
    finally:
        conn.close()

    who = user.full_name + (f" (@{user.username})" if user.username else "")
    lines = [f"Новая заявка №{order_id}", f"Клиент: {who}",
             f"Телефон: {phone or 'не указан'}", ""]
    for n, it in enumerate(draft.items, 1):
        sashes = f", створок: {it.sashes}" if it.sashes else ""
        lines.append(
            f"{n}. {names['product_types'][it.product_type]} "
            f"{int(round(it.width_mm))}×{int(round(it.height_mm))} мм{sashes}, "
            f"{names['opening_types'][it.opening]}, {names['colors'][it.color].lower()}, "
            f"{it.quantity} шт."
        )
    lines += ["", f"Итого: {format_byn(total)} BYN"]
    if draft.delivery_address:
        lines.append(f"Адрес: {draft.delivery_address}")
    if draft.delivery_date:
        lines.append(f"Дата доставки: {draft.delivery_date}")
    if raw_text:
        lines += ["", f"Исходное сообщение: {raw_text[:1000]}"]

    try:
        await bot.send_message(int(MANAGER_CHAT_ID), "\n".join(lines))
    except (TelegramAPIError, ValueError):
        # заказ уже сохранён, клиенту об этом знать не нужно
        logger.exception("Не удалось отправить уведомление менеджеру (заказ №%s)", order_id)


async def finalize(bot: Bot, chat_id: int, user, state: FSMContext,
                   phone: str | None) -> None:
    data = await state.get_data()
    draft = OrderDraft.model_validate_json(data["draft"])
    raw_text = data.get("raw_text")
    # Очищаем состояние до записи: повторное нажатие кнопки не создаст второй заказ.
    await state.clear()

    try:
        conn = get_connection()
        try:
            order_id, total = save_order(
                conn, telegram_id=user.id, name=user.full_name,
                phone=phone, draft=draft, raw_text=raw_text)
        finally:
            conn.close()
    except Exception:
        logger.exception("Не удалось сохранить заказ. Текст заявки: %s", raw_text)
        await bot.send_message(
            chat_id, "Не удалось сохранить заявку. Попробуйте отправить её ещё раз позже.",
            reply_markup=ReplyKeyboardRemove())
        return

    await bot.send_message(
        chat_id,
        f"✅ Заявка №{order_id} принята. Менеджер свяжется с вами для подтверждения.",
        reply_markup=ReplyKeyboardRemove())
    await notify_manager(bot, order_id, total, user, phone, draft, raw_text)


@router.callback_query(OrderFlow.confirming, F.data == "confirm")
async def on_confirm(cb: CallbackQuery, state: FSMContext):
    await cb.answer()
    await cb.message.edit_reply_markup(reply_markup=None)

    conn = get_connection()
    try:
        phone = get_customer_phone(conn, cb.from_user.id)
    finally:
        conn.close()

    if phone:   # клиент уже оставлял номер раньше
        await finalize(cb.bot, cb.message.chat.id, cb.from_user, state, phone)
        return

    await state.set_state(OrderFlow.waiting_phone)
    await cb.message.answer(
        "Оставьте номер телефона, чтобы менеджер мог уточнить детали. "
        "Нажмите кнопку или напишите номер, например +375291234567.",
        reply_markup=ui.phone_keyboard())


@router.message(OrderFlow.waiting_phone, F.contact)
async def on_contact(message: Message, state: FSMContext):
    # Контакт можно переслать от другого человека, берём только свой.
    if message.contact.user_id != message.from_user.id:
        await message.answer("Нужен ваш собственный номер: нажмите кнопку "
                             "«Поделиться номером» или напишите номер текстом.")
        return
    await finalize(message.bot, message.chat.id, message.from_user, state,
                   message.contact.phone_number)


@router.message(OrderFlow.waiting_phone, F.text)
async def on_phone_text(message: Message, state: FSMContext):
    text = message.text.strip()
    if text == ui.NO_PHONE:
        await finalize(message.bot, message.chat.id, message.from_user, state, None)
        return
    digits = re.sub(r"\D", "", text)
    if not PHONE_RE.match(text) or not 9 <= len(digits) <= 15:
        await message.answer("Не похоже на номер. Напишите, например, +375291234567 "
                             "или нажмите кнопку.")
        return
    await finalize(message.bot, message.chat.id, message.from_user, state,
                   ("+" if text.startswith("+") else "") + digits)

# Должен быть последним: ловит кнопки, которые больше не актуальны
# (например, после перезапуска бота состояние в памяти пропадает).
@router.callback_query()
async def stale_button(cb: CallbackQuery):
    await cb.answer("Эта кнопка устарела. Отправьте заявку заново.", show_alert=True)
