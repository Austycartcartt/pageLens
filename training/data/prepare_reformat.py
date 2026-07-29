"""Build training pairs for the "reformat" mode.

No good open dataset exists for "messy unstructured text -> clean markdown
table/list", so this generates synthetic (input, target) pairs entirely in
code: a set of structured records is generated first, then rendered two ways
from the *same* underlying data — as loosely-formatted "messy" prose (the
input) and as a clean markdown table or nested list (the target). Because
both sides come from the same record objects, the target is always a
faithful, lossless restructuring of the input, matching what the "reformat"
system prompt in extension/lib/prompts.ts asks for.

Four record types are covered:
  - schedule   -> table   (meetings: person/day/time/location/topic)
  - contact    -> table   (name/email/phone/company)
  - order      -> table   (item/quantity/price)
  - itinerary  -> list    (day -> several activities; doesn't fit a flat
                            table, exercising the "or a well-organized
                            markdown list" branch of the prompt)

Usage:
    python prepare_reformat.py --count 500 --out reformat_pairs.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import sys

from faker import Faker

fake = Faker()

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
TIMES = [
    "9am", "9:30am", "10am", "10:30am", "11am", "noon", "1pm", "1:30pm",
    "2pm", "2:30pm", "3pm", "3:30pm", "4pm", "4:30pm", "5pm", "7pm",
]
TOPICS = [
    "budget review", "project kickoff", "quarterly planning", "client onboarding",
    "design review", "status update", "contract renewal", "interview",
    "1:1 check-in", "roadmap planning", "vendor call", "team retro", "demo prep",
]
PRODUCTS = [
    "notebook", "wireless mouse", "USB-C cable", "desk lamp", "coffee mug",
    "water bottle", "keyboard", "monitor stand", "webcam", "phone case",
    "backpack", "external hard drive", "power strip", "headphones", "mousepad",
    "sticky notes", "whiteboard marker", "office chair cushion", "laptop sleeve",
    "desk organizer",
]
ACTIVITIES = [
    "land at the airport", "check into the hotel", "walk around downtown",
    "visit the museum", "eat lunch at a local cafe", "tour the old town",
    "relax at the beach", "hike the coastal trail", "visit the market",
    "catch the sunset viewpoint", "take a cooking class", "explore the harbor",
    "visit the botanical garden", "watch a live show", "go souvenir shopping",
    "free afternoon", "early check-out", "catch the flight home",
]


def gen_schedule_records(n: int) -> list[dict]:
    return [
        {
            "person": fake.name(),
            "day": random.choice(DAYS),
            "time": random.choice(TIMES),
            "location": random.choice(
                [
                    f"Room {random.randint(100, 499)}",
                    "Zoom",
                    "Conference Room A",
                    "Main Hall",
                    fake.street_address(),
                ]
            ),
            "topic": random.choice(TOPICS),
        }
        for _ in range(n)
    ]


SCHEDULE_TEMPLATES = [
    "{topic} with {person} on {day} at {time} in {location}",
    "meet {person} {day} {time} - {location} ({topic})",
    "{person}: {day} {time}, {location}, re {topic}",
    "{day} {time} - {topic} w/ {person} @ {location}",
]


def render_schedule_messy(records: list[dict]) -> str:
    connectors = [", then ", "; ", ".\n", ", also ", " — ", ". "]
    parts = [random.choice(SCHEDULE_TEMPLATES).format(**r) for r in records]
    out = parts[0]
    for part in parts[1:]:
        out += random.choice(connectors) + part
    return out.strip().capitalize()


def render_schedule_table(records: list[dict]) -> str:
    header = "| Person | Day | Time | Location | Topic |"
    sep = "| --- | --- | --- | --- | --- |"
    rows = [f"| {r['person']} | {r['day']} | {r['time']} | {r['location']} | {r['topic']} |" for r in records]
    return "\n".join([header, sep, *rows])


def gen_contact_records(n: int) -> list[dict]:
    return [
        {
            "name": fake.name(),
            "email": fake.email(),
            "phone": fake.phone_number(),
            "company": fake.company(),
        }
        for _ in range(n)
    ]


CONTACT_TEMPLATES = [
    "{name} - {email} - {phone} - {company}",
    "{name}, {company}, {phone}, {email}",
    "{name} ({company}) can be reached at {email} or {phone}",
    "{name} | {phone} | {email} | {company}",
]


def render_contact_messy(records: list[dict]) -> str:
    connectors = ["; ", "\n", ", ", " / "]
    parts = [random.choice(CONTACT_TEMPLATES).format(**r) for r in records]
    return random.choice(connectors).join(parts)


def render_contact_table(records: list[dict]) -> str:
    header = "| Name | Email | Phone | Company |"
    sep = "| --- | --- | --- | --- |"
    rows = [f"| {r['name']} | {r['email']} | {r['phone']} | {r['company']} |" for r in records]
    return "\n".join([header, sep, *rows])


def gen_order_records(n: int) -> list[dict]:
    return [
        {
            "item": random.choice(PRODUCTS),
            "quantity": random.randint(1, 8),
            "price": f"{random.uniform(2, 60):.2f}",
        }
        for _ in range(n)
    ]


ORDER_TEMPLATES = [
    "{quantity}x {item} at ${price} each",
    "{quantity} {item} for ${price} apiece",
    "{item} x{quantity} - ${price}",
    "{quantity} x {item} (${price}/unit)",
]


def render_order_messy(records: list[dict]) -> str:
    connectors = [", ", "; ", "\n", ", plus ", ". "]
    parts = [random.choice(ORDER_TEMPLATES).format(**r) for r in records]
    return random.choice(connectors).join(parts)


def render_order_table(records: list[dict]) -> str:
    header = "| Item | Quantity | Price |"
    sep = "| --- | --- | --- |"
    rows = [f"| {r['item']} | {r['quantity']} | ${r['price']} |" for r in records]
    return "\n".join([header, sep, *rows])


def gen_itinerary_records(n_days: int) -> list[dict]:
    days = []
    for i in range(n_days):
        n_activities = random.randint(2, 4)
        activities = random.sample(ACTIVITIES, n_activities)
        if random.random() < 0.3:
            activities[-1] = f"dinner with {fake.first_name()} at {random.choice(TIMES)}"
        days.append({"day_number": i + 1, "activities": activities})
    return days


def render_itinerary_messy(days: list[dict]) -> str:
    parts = []
    for d in days:
        acts = ", ".join(a[0].upper() + a[1:] for a in d["activities"])
        parts.append(f"Day {d['day_number']}: {acts}.")
    return " ".join(parts)


def render_itinerary_list(days: list[dict]) -> str:
    blocks = []
    for d in days:
        lines = [f"- **Day {d['day_number']}**"]
        for a in d["activities"]:
            lines.append(f"  - {a[0].upper() + a[1:]}")
        blocks.append("\n".join(lines))
    return "\n".join(blocks)


GENERATORS = {
    "schedule": (lambda: gen_schedule_records(random.randint(4, 10)), render_schedule_messy, render_schedule_table),
    "contact": (lambda: gen_contact_records(random.randint(4, 10)), render_contact_messy, render_contact_table),
    "order": (lambda: gen_order_records(random.randint(4, 10)), render_order_messy, render_order_table),
    "itinerary": (lambda: gen_itinerary_records(random.randint(3, 6)), render_itinerary_messy, render_itinerary_list),
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=500)
    parser.add_argument("--out", default="reformat_pairs.jsonl")
    parser.add_argument("--seed", type=int, default=None)
    args = parser.parse_args()

    if args.seed is not None:
        random.seed(args.seed)
        Faker.seed(args.seed)

    kinds = list(GENERATORS.keys())
    written = 0
    with open(args.out, "w", encoding="utf-8") as f:
        while written < args.count:
            kind = kinds[written % len(kinds)]
            gen_records, render_messy, render_target = GENERATORS[kind]
            records = gen_records()
            messy = render_messy(records)
            target = render_target(records)

            pair = {"mode": "reformat", "title": None, "input": messy, "target": target}
            f.write(json.dumps(pair, ensure_ascii=False) + "\n")
            written += 1
            if written % 100 == 0:
                print(f"  {written}/{args.count} written", file=sys.stderr)

    print(f"Wrote {written} reformat pairs to {args.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
