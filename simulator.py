"""
Универсальный симулятор датчиков.
Периодически (каждые 10 секунд) синхронизируется с API:
- удалённые пациенты → задачи отменяются
- новые пациенты → задачи запускаются
"""

from __future__ import annotations

import argparse
import asyncio
import random
import sys
import time
from enum import Enum

import httpx


DEFAULT_API_BASE = "http://127.0.0.1:8000"
DEFAULT_READINGS_URL = f"{DEFAULT_API_BASE}/api/readings"


class Scenario(str, Enum):
    NORMAL = "normal"
    BRADYCARDIA = "bradycardia"
    TACHYCARDIA = "tachycardia"
    PAUSE = "pause"
    FEVER = "fever"


# ─── Отправка ─────────────────────────────────────────────────
async def send(client: httpx.AsyncClient, url: str, sensor_id: int, value: float) -> None:
    try:
        r = await client.post(url, json={"sensor_id": sensor_id, "value": value}, timeout=5.0)
        if r.status_code not in (200, 201):
            # 404 больше не считаем фатальной ошибкой — просто пропускаем
            if r.status_code == 404:
                return
            print(f"[WARN] sensor={sensor_id} value={value} → {r.status_code} {r.text[:120]}")
    except httpx.HTTPError as e:
        print(f"[ERR] sensor={sensor_id} value={value}: {e}")


# ─── Генераторы ──────────────────────────────────────────────
class HeartRateGenerator:
    def __init__(self, scenario: str | None = None,
                 base: float = 70.0, noise: float = 3.0) -> None:
        self.scenario = scenario
        self.base = base
        self.noise = noise
        self.value = base
        self.episode: str | None = None
        self.episode_until: float = 0.0
        self.last_episode_end: float = time.time()

    def next_value(self) -> float:
        now = time.time()
        if self.scenario == Scenario.NORMAL:
            return self._normal()
        if self.scenario:
            return self._for(self.scenario)
        if self.episode and now < self.episode_until:
            return self._for(self.episode)
        if self.episode and now >= self.episode_until:
            self.last_episode_end = now
            self.episode = None
        self._maybe_start_episode(now)
        if self.episode:
            return self._for(self.episode)
        return self._normal()

    def _maybe_start_episode(self, now: float) -> None:
        if now - self.last_episode_end < random.randint(120, 300):
            return
        choice = random.choices(
            ["bradycardia", "tachycardia", "pause"],
            weights=[5, 3, 2],
            k=1,
        )[0]
        duration = {
            "bradycardia": random.randint(30, 60),
            "tachycardia": random.randint(20, 40),
            "pause":       random.randint(3, 5),
        }[choice]
        self.episode = choice
        self.episode_until = now + duration
        print(f"[HR] episode start: {choice} for {duration}s")

    def _normal(self) -> float:
        self.value += random.uniform(-self.noise, self.noise)
        self.value = max(60.0, min(100.0, self.value))
        return round(self.value, 1)

    def _for(self, episode: str) -> float:
        if episode == "bradycardia":
            return round(random.uniform(40.0, 50.0), 1)
        if episode == "tachycardia":
            return round(random.uniform(130.0, 150.0), 1)
        if episode == "pause":
            return 0.0
        return self._normal()


class TemperatureGenerator:
    def __init__(self, scenario: str | None = None,
                 base: float = 36.6, noise: float = 0.15) -> None:
        self.scenario = scenario
        self.base = base
        self.noise = noise
        self.value = base
        self.episode: str | None = None
        self.episode_until: float = 0.0
        self.last_episode_end: float = time.time()

    def next_value(self) -> float:
        now = time.time()
        if self.scenario == Scenario.NORMAL:
            return self._normal()
        if self.scenario:
            return self._for(self.scenario)
        if self.episode and now < self.episode_until:
            return self._for(self.episode)
        if self.episode and now >= self.episode_until:
            self.last_episode_end = now
            self.episode = None
        self._maybe_start_episode(now)
        if self.episode:
            return self._for(self.episode)
        return self._normal()

    def _maybe_start_episode(self, now: float) -> None:
        if now - self.last_episode_end < random.randint(300, 600):
            return
        duration = random.randint(60, 120)
        self.episode = "fever"
        self.episode_until = now + duration
        print(f"[TEMP] episode start: fever for {duration}s")

    def _normal(self) -> float:
        self.value += random.uniform(-self.noise, self.noise)
        self.value = max(36.3, min(36.9, self.value))
        return round(self.value, 2)

    def _for(self, episode: str) -> float:
        if episode == "fever":
            return round(random.uniform(38.5, 39.5), 2)
        return self._normal()


# ─── Асинхронные циклы ──────────────────────────────────────
async def run_heart_rate(client, url, sensor_id, gen, period, stop_event):
    print(f"[HR]   sensor={sensor_id} period={period}s scenario={gen.scenario or 'random'}")
    while not stop_event.is_set():
        v = gen.next_value()
        await send(client, url, sensor_id, v)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=period)
        except asyncio.TimeoutError:
            pass


async def run_temperature(client, url, sensor_id, gen, period, stop_event):
    print(f"[TEMP] sensor={sensor_id} period={period}s scenario={gen.scenario or 'random'}")
    while not stop_event.is_set():
        v = gen.next_value()
        await send(client, url, sensor_id, v)
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=period)
        except asyncio.TimeoutError:
            pass


# ─── Запросы к API ───────────────────────────────────────────
async def get_patients(client: httpx.AsyncClient, api_base: str) -> list[dict]:
    res = await client.get(f"{api_base}/api/patients")
    res.raise_for_status()
    return res.json()


async def get_patient_sensors(client: httpx.AsyncClient, api_base: str, patient_id: int) -> list[dict]:
    res = await client.get(f"{api_base}/api/patients/{patient_id}/sensors")
    res.raise_for_status()
    return res.json()


# ─── Один пациент ────────────────────────────────────────────
async def start_patient(
    client, url, patient_id, patient_code, sensors,
    hr_scen, temp_scen, hr_period, temp_period
):
    hr_sensor_id = None
    temp_sensor_id = None

    for s in sensors:
        if s["type"] == "heart_rate_ecg":
            hr_sensor_id = s["id"]
        elif s["type"] == "temperature":
            temp_sensor_id = s["id"]

    print(f"\n[PATIENT {patient_code}] Запуск симуляции:")
    if hr_sensor_id:
        print(f"  → ЭКГ (sensor_id={hr_sensor_id}), сценарий: {hr_scen or 'random'}")
    if temp_sensor_id:
        print(f"  → Температура (sensor_id={temp_sensor_id}), сценарий: {temp_scen or 'random'}")

    stop_event = asyncio.Event()
    tasks = []
    if hr_sensor_id:
        hr_gen = HeartRateGenerator(scenario=hr_scen)
        tasks.append(asyncio.create_task(
            run_heart_rate(client, url, hr_sensor_id, hr_gen, hr_period, stop_event)
        ))
    if temp_sensor_id:
        temp_gen = TemperatureGenerator(scenario=temp_scen)
        tasks.append(asyncio.create_task(
            run_temperature(client, url, temp_sensor_id, temp_gen, temp_period, stop_event)
        ))

    return stop_event, tasks


async def stop_patient(patient_id, patient_code, entry):
    stop_event, tasks = entry
    print(f"[SYNC] Пациент {patient_code} (id={patient_id}) удалён — останавливаем симуляцию.")
    stop_event.set()
    for t in tasks:
        t.cancel()
    await asyncio.gather(*tasks, return_exceptions=True)


# ─── Синхронизация ───────────────────────────────────────────
async def resync_loop(
    client, url, api_base,
    hr_scen, temp_scen, hr_period, temp_period,
    patient_entries: dict[int, tuple[str, tuple]],
    stop_event: asyncio.Event
):
    while not stop_event.is_set():
        try:
            patients = await get_patients(client, api_base)
        except Exception as e:
            print(f"[SYNC] Ошибка получения пациентов: {e}")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=5)
            except asyncio.TimeoutError:
                pass
            continue

        current_ids = {p["id"] for p in patients}

        # Удалённые пациенты
        for pid in list(patient_entries.keys()):
            if pid not in current_ids:
                code, entry = patient_entries[pid]
                await stop_patient(pid, code, entry)
                del patient_entries[pid]

        # Новые пациенты
        for p in patients:
            if p["id"] in patient_entries:
                continue
            try:
                sensors = await get_patient_sensors(client, api_base, p["id"])
                if not sensors:
                    print(f"[SYNC] У пациента {p['code']} нет датчиков.")
                    continue
                entry = await start_patient(
                    client, url, p["id"], p["code"], sensors,
                    hr_scen, temp_scen, hr_period, temp_period
                )
                patient_entries[p["id"]] = (p["code"], entry)
            except Exception as e:
                print(f"[SYNC] Ошибка для {p['code']}: {e}")

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=10)
        except asyncio.TimeoutError:
            pass


# ─── CLI ────────────────────────────────────────────────────
def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Универсальный симулятор датчиков")
    p.add_argument("--scenario", choices=[s.value for s in Scenario],
                   help="bradycardia/tachycardia/pause → ЭКГ, fever → температура")
    p.add_argument("--hr-scenario", choices=["normal", "bradycardia", "tachycardia", "pause"])
    p.add_argument("--temp-scenario", choices=["normal", "fever"])
    p.add_argument("--api-base", default=DEFAULT_API_BASE)
    p.add_argument("--url", default=DEFAULT_READINGS_URL)
    p.add_argument("--hr-period", type=float, default=1.0)
    p.add_argument("--temp-period", type=float, default=10.0)
    p.add_argument("--duration", type=int, default=0)
    return p.parse_args()


def resolve_scenarios(args):
    hr = args.hr_scenario
    tp = args.temp_scenario
    if args.scenario:
        if args.scenario in ("bradycardia", "tachycardia", "pause"):
            hr = args.scenario
        elif args.scenario == "fever":
            tp = args.scenario
        elif args.scenario == "normal":
            hr = hr or "normal"
            tp = tp or "normal"
    return hr, tp


async def main():
    args = parse_args()
    hr_scen, temp_scen = resolve_scenarios(args)
    api_base = args.api_base.rstrip("/")

    print(f"[START] API={api_base}, url={args.url}")

    async with httpx.AsyncClient(trust_env=False) as client:
        patient_entries: dict[int, tuple[str, tuple]] = {}
        stop_event = asyncio.Event()

        sync_task = asyncio.create_task(
            resync_loop(
                client, args.url, api_base,
                hr_scen, temp_scen, args.hr_period, args.temp_period,
                patient_entries, stop_event
            )
        )

        try:
            if args.duration > 0:
                await asyncio.sleep(args.duration)
            else:
                await sync_task
        except asyncio.CancelledError:
            pass
        finally:
            stop_event.set()
            sync_task.cancel()
            for pid, (code, entry) in list(patient_entries.items()):
                await stop_patient(pid, code, entry)
            await asyncio.gather(sync_task, return_exceptions=True)

    print("[STOP] simulator finished")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[STOP] interrupted (Ctrl+C)")
        sys.exit(0)