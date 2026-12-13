from __future__ import annotations

import argparse
import asyncio
import random
import sys
import time
from enum import Enum

import httpx


SENSOR_HR_ECG = 3
SENSOR_TEMP = 4

DEFAULT_URL = "http://127.0.0.1:8000/api/readings"  


class Scenario(str, Enum):
    NORMAL = "normal"                 # только норма, без эпизодов
    BRADYCARDIA = "bradycardia"       # принудительный эпизод на ЭКГ
    TACHYCARDIA = "tachycardia"       # принудительный эпизод на ЭКГ
    PAUSE = "pause"                   # принудительный эпизод на ЭКГ
    FEVER = "fever"                   # принудительная лихорадка


#  Отправка
async def send(client: httpx.AsyncClient, url: str, sensor_id: int, value: float) -> None:
    try:
        r = await client.post(url, json={"sensor_id": sensor_id, "value": value}, timeout=5.0)
        if r.status_code not in (200, 201):
            print(f"[WARN] sensor={sensor_id} value={value} → {r.status_code} {r.text[:120]}")
    except httpx.HTTPError as e:
        print(f"[ERR] sensor={sensor_id} value={value}: {e}")


#  Генератор пульса (heart_rate_ecg)
class HeartRateGenerator:
    """Норма: 60–100. Эпизоды — бради/тахи/пауза."""

    def __init__(self, scenario: str | None = None,
                 base: float = 70.0, noise: float = 3.0) -> None:
        self.scenario = scenario
        self.base = base
        self.noise = noise
        self.value = base

        # состояние эпизода
        self.episode: str | None = None
        self.episode_until: float = 0.0
        self.last_episode_end: float = time.time()

    def next_value(self) -> float:
        now = time.time()

        # Принудительный сценарий — выдаём его значение всегда
        if self.scenario == Scenario.NORMAL:
            return self._normal()
        if self.scenario:
            return self._for(self.scenario)

        # Идёт эпизод — продолжаем
        if self.episode and now < self.episode_until:
            return self._for(self.episode)

        # Эпизод закончился — сброс
        if self.episode and now >= self.episode_until:
            self.last_episode_end = now
            self.episode = None

        # Может, начать новый эпизод
        self._maybe_start_episode(now)
        if self.episode:
            return self._for(self.episode)

        # Норма
        return self._normal()

    def _maybe_start_episode(self, now: float) -> None:
        # Не чаще, чем раз в 120–300 сек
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
            # нет R-R интервала
            return 0.0
        return self._normal()


#  Генератор температуры
class TemperatureGenerator:
    """Норма: 36.4–36.8. Эпизоды — лихорадка."""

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


#  Асинхронные циклы
async def run_heart_rate(client: httpx.AsyncClient, url: str,
                         gen: HeartRateGenerator, period: float) -> None:
    print(f"[HR]   sensor={SENSOR_HR_ECG} period={period}s scenario={gen.scenario or 'random'}")
    while True:
        v = gen.next_value()
        await send(client, url, SENSOR_HR_ECG, v)
        await asyncio.sleep(period)


async def run_temperature(client: httpx.AsyncClient, url: str,
                          gen: TemperatureGenerator, period: float) -> None:
    print(f"[TEMP] sensor={SENSOR_TEMP} period={period}s scenario={gen.scenario or 'random'}")
    while True:
        v = gen.next_value()
        await send(client, url, SENSOR_TEMP, v)
        await asyncio.sleep(period)




def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Симулятор датчиков для Hospital")
    p.add_argument(
        "--scenario", choices=[s.value for s in Scenario],
        help="Применить к соответствующему датчику: bradycardia/tachycardia/pause → ЭКГ, fever → температура",
    )
    p.add_argument("--hr-scenario", choices=["normal", "bradycardia", "tachycardia", "pause"])
    p.add_argument("--temp-scenario", choices=["normal", "fever"])
    p.add_argument("--url", default=DEFAULT_URL)
    p.add_argument("--hr-period", type=float, default=1.0, help="сек между показаниями пульса")
    p.add_argument("--temp-period", type=float, default=10.0, help="сек между показаниями температуры")
    p.add_argument("--duration", type=int, default=0, help="сек, 0 = бесконечно")
    return p.parse_args()


def resolve_scenarios(args: argparse.Namespace) -> tuple[str | None, str | None]:
    """--scenario — короткий путь; --hr-scenario/--temp-scenario — точный."""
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


async def main() -> None:
    args = parse_args()
    hr_scen, temp_scen = resolve_scenarios(args)

    hr_gen = HeartRateGenerator(scenario=hr_scen)
    temp_gen = TemperatureGenerator(scenario=temp_scen)

    print(f"[START] url={args.url} hr_scenario={hr_scen or 'random'} temp_scenario={temp_scen or 'random'}")

    tasks: list[asyncio.Task] = []
    async with httpx.AsyncClient(trust_env=False) as client:
        tasks = [
            asyncio.create_task(run_heart_rate(client, args.url, hr_gen, args.hr_period)),
            asyncio.create_task(run_temperature(client, args.url, temp_gen, args.temp_period)),
        ]
        try:
            if args.duration > 0:
                await asyncio.sleep(args.duration)
            else:
                await asyncio.gather(*tasks)
        except asyncio.CancelledError:
            pass
        finally:
            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    print("[STOP] simulator finished")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n[STOP] interrupted (Ctrl+C)")
        sys.exit(0)