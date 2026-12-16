from aiogram.fsm.state import State, StatesGroup


class Flow(StatesGroup):
    sub_add = State()
    ct_title = State()
    ct_desc = State()
    ct_prize = State()
    ct_winners = State()
    ct_hours = State()
    cu_label = State()
    cu_kind = State()
    cu_payload = State()
    cu_photo = State()
    cg_name = State()
    bc = State()
    txt = State()
    banner = State()
    ai_limit = State()
    ai_prompt = State()
    search = State()
