"""
Load test of the API. Each simulated user is one student: opens a session once, then looks at
the wallet, asks questions and checks messages. See README.md here for how to run it.

Run it against a local server only, with LLM_DISABLED=1: the numbers are then those of our own
code, without waiting for (or paying) a model provider.
"""

import random

from locust import HttpUser, between, task

PERSONAS = ["p_an", "p_binh", "p_chi"]
QUESTIONS = [
    "Tháng này mình tiêu bao nhiêu?",
    "Mình có nên trả góp tai nghe 2 triệu không?",
    "Chào Alune",
]
MESSAGES = [
    "Tai khoan cua ban bi khoa, bam vao link de xac minh ngay",
    "Chieu nay di an com khong",
]


class Student(HttpUser):
    wait_time = between(1, 3)  # seconds a person pauses between two actions

    def on_start(self) -> None:
        reply = self.client.post("/api/session", json={"persona_id": random.choice(PERSONAS)})
        reply.raise_for_status()
        self.client.headers["Authorization"] = f"Bearer {reply.json()['token']}"

    # The number in @task is a weight: wallet is opened 5 times as often as the plan
    @task(5)
    def wallet(self) -> None:
        self.client.get("/api/wallet")

    @task(3)
    def transactions(self) -> None:
        self.client.get("/api/transactions")

    @task(2)
    def insights(self) -> None:
        self.client.get("/api/insights")

    @task(3)
    def chat(self) -> None:
        self.client.post("/api/chat", json={"message": random.choice(QUESTIONS)})

    @task(2)
    def scam_check(self) -> None:
        self.client.post("/api/scam/check", json={"text": random.choice(MESSAGES)})

    @task(1)
    def plan(self) -> None:
        self.client.post("/api/plan", json={"amount": 2_000_000, "item": "tai nghe"})
