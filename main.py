from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import uuid
import json
from datetime import datetime

app = FastAPI()

sessions = {}

ANSWERS_FILE = "answers.json"

QUESTIONS = [
    "Работодатель хотела бы узнать: какие у вас были клиенты и сколько клиентов вы вели одновременно?",
    "Следующий вопрос от работодателя: расскажите, пожалуйста, про самого сложного клиента в вашей практике — чем именно он был непростым и как вы выстраивали с ним работу?",
    "Следующий вопрос от работодателя: какие именно товары или услуги вы продавали? Пожалуйста, перечислите их все.",
    "Следующий вопрос от работодателя: какие у вас зарплатные ожидания (оклад и совокупно) на руки?",
    "Подскажите, вам подходит удаленный формат работы?",
]

REACTIONS = {
    0: "Записала.",
    1: "Добавлю это к вашему ответу.",
    2: "Поняла, такой объём перечислить действительно сложно.",
    3: "Приняла, зафиксирую эти цифры.",
    4: "Записала. И ещё один момент: вы готовы пройти входное тестирование?",
}


def save_answer(sid: str, questions: list, answers: list):
    record = {
        "session_id": sid,
        "timestamp": datetime.now().isoformat(),
        "answers": [
            {"question": q, "answer": a}
            for q, a in zip(questions, answers)
        ],
    }
    try:
        with open(ANSWERS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
    except Exception as e:
        print(f"Ошибка записи answers.json: {e}")


class ChatIn(BaseModel):
    session_id: str | None = None
    message: str


class ChatOut(BaseModel):
    session_id: str
    reply: str
    finished: bool


@app.post("/api/chat", response_model=ChatOut)
def chat(inp: ChatIn):
    sid = inp.session_id or str(uuid.uuid4())
    state = sessions.setdefault(sid, {"step": 0, "answers": []})

    if state["step"] >= len(QUESTIONS):
        state["step"] = 0
        state["answers"] = []

    state["answers"].append(inp.message.strip())
    state["step"] += 1

    if state["step"] >= len(QUESTIONS):
        summary_lines = ["В разговоре с кандидатом я узнал:"]
        for q, a in zip(QUESTIONS, state["answers"]):
            summary_lines.append(f"- {q} Ответ:\n- {a}")
        summary_lines.append("\nВопросы к работодателю, на которые помощник не смог ответить:\nВопросов не было")
        summary_lines.append("\nЕсли у вас остались вопросы к работодателю — напишите их сюда, я передам.")
        summary_lines.append("Всё зафиксировала, спасибо. Ответы уже у представителя работодателя.")

        save_answer(sid, QUESTIONS, state["answers"])

        return ChatOut(session_id=sid, reply="\n".join(summary_lines), finished=True)

    reaction = REACTIONS.get(state["step"] - 1, "Записала.")
    next_q = QUESTIONS[state["step"]]
    return ChatOut(session_id=sid, reply=f"{reaction} {next_q}", finished=False)


@app.get("/api/answers")
def get_answers():
    try:
        with open(ANSWERS_FILE, "r", encoding="utf-8") as f:
            records = [json.loads(line) for line in f if line.strip()]
        return {"count": len(records), "answers": records}
    except FileNotFoundError:
        return {"count": 0, "answers": []}


@app.get("/")
def index():
    return FileResponse("static/index.html")


app.mount("/static", StaticFiles(directory="static"), name="static")
