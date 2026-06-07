#!/usr/bin/env python3
"""
macros.py — a tiny local macro & calorie tracker.

Track what you eat during the day from a built-in food list, add your own
foods, and see running totals. Everything is stored in plain JSON files next
to this script, so it's fully offline and private.

Foods come in two flavours:
  * per-100g foods  (e.g. chicken) -> you log the GRAMS you ate
  * per-unit foods  (e.g. tortilla, egg, cup of coffee) -> you log the COUNT

Quick start (interactive menu):
    py macros.py

Or use subcommands directly:
    py macros.py foods                  # list known foods
    py macros.py add "chicken breast" 200
    py macros.py add tortilla 2
    py macros.py today
    py macros.py addfood "my bar" 20 22 9 250            # per 100g
    py macros.py addfood "energy gel" 0 25 0 100 --unit gel
    py macros.py rm 2
"""

import argparse
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FOODS_FILE = os.path.join(HERE, "foods.json")
LOG_FILE = os.path.join(HERE, "log.json")

# Per-person daily targets (calories + macros in grams). These are constants
# tuned for each person's stats, a moderate fat-loss deficit, and high protein
# for muscle retention during strength training. Edit freely.
PROFILES = {
    "him": {
        "label": "Him",
        "kcal": 2300, "p": 210, "c": 210, "f": 70,
        "blurb": "28y, 103 kg, 187 cm, strength 3-4x/wk, ~8-10k steps",
    },
    "her": {
        "label": "Her",
        "kcal": 1900, "p": 140, "c": 200, "f": 60,
        "blurb": "24y, 65 kg, 170 cm, strength 3-4x/wk, ~8k steps",
    },
}

# Each food is [protein_g, carbs_g, fat_g, kcal, unit].
#   unit == "100g"  -> values are PER 100 GRAMS; you log grams.
#   unit == <other> -> values are PER 1 <unit>;   you log a count.
DEFAULT_FOODS = {
    # --- per 100g ---
    "chicken breast": [31.0, 0.0, 3.6, 165, "100g"],
    "lean ground beef": [26.0, 0.0, 10.0, 190, "100g"],
    "ground beef 80/20": [26.0, 0.0, 20.0, 287, "100g"],
    "white rice (cooked)": [2.7, 28.0, 0.3, 130, "100g"],
    "brown rice (cooked)": [2.6, 23.0, 0.9, 112, "100g"],
    "potato (cooked)": [2.0, 17.0, 0.1, 87, "100g"],
    "sweet potato (cooked)": [2.0, 20.0, 0.1, 90, "100g"],
    "seeded bread": [10.0, 38.0, 6.5, 250, "100g"],
    "white bread": [9.0, 49.0, 3.2, 265, "100g"],
    "whey isolate": [90.0, 2.0, 1.0, 375, "100g"],
    "cookies": [5.0, 64.0, 23.0, 480, "100g"],
    "oats (dry)": [13.0, 67.0, 7.0, 379, "100g"],
    "pasta (cooked)": [5.0, 25.0, 1.1, 131, "100g"],
    "greek yogurt (plain)": [10.0, 3.6, 0.4, 59, "100g"],
    "cheddar cheese": [25.0, 1.3, 33.0, 403, "100g"],
    "whole milk": [3.2, 4.8, 3.6, 61, "100g"],
    "skim milk": [3.4, 5.0, 0.1, 35, "100g"],
    "salmon": [25.0, 0.0, 13.0, 208, "100g"],
    "tuna (canned in water)": [26.0, 0.0, 1.0, 116, "100g"],
    "egg white": [11.0, 0.7, 0.2, 52, "100g"],
    "broccoli": [2.8, 7.0, 0.4, 34, "100g"],
    "cucumber": [0.7, 3.6, 0.1, 15, "100g"],
    "black beans (cooked)": [9.0, 24.0, 0.5, 132, "100g"],
    "chocolate protein pudding": [8.0, 10.0, 2.5, 95, "100g"],
    "banana": [1.1, 23.0, 0.3, 89, "100g"],
    "apple": [0.3, 14.0, 0.2, 52, "100g"],
    "almonds": [21.0, 22.0, 49.0, 579, "100g"],
    "peanut butter": [25.0, 20.0, 50.0, 588, "100g"],
    "olive oil": [0.0, 0.0, 100.0, 884, "100g"],
    # --- per unit / per piece ---
    "egg": [6.3, 0.4, 4.8, 72, "egg"],
    "tortilla": [6.0, 40.0, 7.0, 250, "tortilla"],
    "coffee with milk": [1.0, 1.5, 1.0, 20, "cup"],
}


# ---------- storage helpers ----------

def load_foods():
    if not os.path.exists(FOODS_FILE):
        save_foods(DEFAULT_FOODS)
        return dict(DEFAULT_FOODS)
    with open(FOODS_FILE, "r", encoding="utf-8") as f:
        foods = json.load(f)
    # Tolerate old 4-element entries (treated as per 100g).
    for name, val in foods.items():
        if len(val) == 4:
            foods[name] = list(val) + ["100g"]
    return foods


def save_foods(foods):
    with open(FOODS_FILE, "w", encoding="utf-8") as f:
        json.dump(foods, f, indent=2, ensure_ascii=False)


def log_path(person=None):
    """File holding a person's daily log. person=None keeps the original
    single-user log.json (used by the command-line tool)."""
    if person:
        return os.path.join(HERE, f"log_{person}.json")
    return LOG_FILE


def load_log(person=None):
    path = log_path(person)
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_log(log, person=None):
    with open(log_path(person), "w", encoding="utf-8") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)


def today_key():
    return dt.date.today().isoformat()


# ---------- core logic ----------

def food_unit(val):
    return val[4] if len(val) > 4 else "100g"


def find_food(foods, name):
    """Resolve a food name: exact match first, then unique case-insensitive
    substring match. Returns (canonical_name, value) or (None, None)."""
    if name in foods:
        return name, foods[name]
    low = name.strip().lower()
    exact_ci = [k for k in foods if k.lower() == low]
    if exact_ci:
        return exact_ci[0], foods[exact_ci[0]]
    partial = [k for k in foods if low in k.lower()]
    if len(partial) == 1:
        return partial[0], foods[partial[0]]
    if len(partial) > 1:
        print(f"'{name}' is ambiguous. Did you mean one of:")
        for k in partial:
            print(f"  - {k}")
        return None, None
    return None, None


def macros_for(val, amount):
    """Scale a food's macros by the logged amount. For per-100g foods the
    amount is grams; for per-unit foods it's a count."""
    unit = food_unit(val)
    factor = (amount / 100.0) if unit == "100g" else amount
    p, c, fat, kcal = val[0], val[1], val[2], val[3]
    return [p * factor, c * factor, fat * factor, kcal * factor]


def amount_label(amount, unit):
    if unit == "100g":
        return f"{amount:g}g"
    plural = unit + ("s" if amount != 1 and not unit.endswith("s") else "")
    return f"{amount:g} {plural}"


def describe_entry(amount, unit, name):
    """Human phrase for a logged item, e.g. '200g chicken breast', '3 eggs',
    '2 cups coffee with milk'. Avoids repeating the name when it equals the
    unit (so 'egg'/'egg' -> just '3 eggs')."""
    if unit == "100g":
        return f"{amount:g}g {name}"
    label = amount_label(amount, unit)
    if unit.lower() == name.lower():
        return label
    return f"{label} {name}"


def totals_for_day(entries):
    t = [0.0, 0.0, 0.0, 0.0]
    for e in entries:
        for i in range(4):
            t[i] += e["macros"][i]
    return t


# ---------- commands ----------

def cmd_foods(args):
    foods = load_foods()
    print(f"{'food':<26}{'P':>7}{'C':>7}{'F':>7}{'kcal':>7}   basis")
    print("-" * 62)
    for name in sorted(foods):
        val = foods[name]
        p, c, fat, kcal = val[0], val[1], val[2], val[3]
        unit = food_unit(val)
        basis = "per 100g" if unit == "100g" else f"per {unit}"
        print(f"{name:<26}{p:>7.1f}{c:>7.1f}{fat:>7.1f}{kcal:>7.0f}   {basis}")
    print(f"\n{len(foods)} foods. Add your own with: "
          f"addfood \"name\" P C F kcal [--unit piece]")


def cmd_add(args, date=None):
    foods = load_foods()
    name, val = find_food(foods, args.food)
    if name is None:
        if args.food.lower() not in [k.lower() for k in foods]:
            print(f"No food matching '{args.food}'. See 'foods' for the list, "
                  f"or add it with 'addfood'.")
        return
    amount = args.grams
    unit = food_unit(val)
    entry = {
        "food": name,
        "amount": amount,
        "unit": unit,
        "macros": macros_for(val, amount),
    }
    log = load_log()
    day = date or today_key()
    log.setdefault(day, []).append(entry)
    save_log(log)
    p, c, fat, kcal = entry["macros"]
    print(f"Added {describe_entry(amount, unit, name)}  ->  "
          f"P {p:.1f}  C {c:.1f}  F {fat:.1f}  {kcal:.0f} kcal")
    _print_day(log[day], day)


def cmd_today(args, date=None):
    log = load_log()
    day = date or today_key()
    _print_day(log.get(day, []), day)


def cmd_rm(args, date=None):
    log = load_log()
    day = date or today_key()
    entries = log.get(day, [])
    idx = args.index
    if idx < 1 or idx > len(entries):
        print(f"No entry #{idx} for {day}. There are {len(entries)} entries.")
        return
    removed = entries.pop(idx - 1)
    save_log(log)
    print(f"Removed {describe_entry(removed['amount'], removed['unit'], removed['food'])}.")
    _print_day(entries, day)


def cmd_clear(args, date=None):
    log = load_log()
    day = date or today_key()
    if day in log:
        del log[day]
        save_log(log)
        print(f"Cleared all entries for {day}.")
    else:
        print(f"Nothing logged for {day}.")


def cmd_addfood(args):
    foods = load_foods()
    name = args.name.strip()
    unit = (args.unit or "100g").strip()
    foods[name] = [args.protein, args.carbs, args.fat, args.kcal, unit]
    save_foods(foods)
    basis = "per 100g" if unit == "100g" else f"per {unit}"
    print(f"Saved '{name}': P {args.protein} C {args.carbs} F {args.fat} "
          f"{args.kcal} kcal ({basis})")


def _print_day(entries, day):
    label = "Today" if day == today_key() else day
    print(f"\n=== {label} ({day}) ===")
    if not entries:
        print("  (nothing logged yet)")
        return
    print(f"  {'#':>2}  {'food':<24}{'amount':>11}"
          f"{'P':>7}{'C':>7}{'F':>7}{'kcal':>7}")
    for i, e in enumerate(entries, 1):
        p, c, fat, kcal = e["macros"]
        amt = amount_label(e["amount"], e.get("unit", "100g"))
        print(f"  {i:>2}  {e['food']:<24}{amt:>11}"
              f"{p:>7.1f}{c:>7.1f}{fat:>7.1f}{kcal:>7.0f}")
    p, c, fat, kcal = totals_for_day(entries)
    print("  " + "-" * 65)
    print(f"  {'':>2}  {'TOTAL':<24}{'':>11}"
          f"{p:>7.1f}{c:>7.1f}{fat:>7.1f}{kcal:>7.0f}")


# ---------- interactive mode ----------

INTERACTIVE_HELP = """
Commands:
  add <food> <amount>    log a food. amount = grams for per-100g foods,
                         or a count for per-unit foods (e.g. add tortilla 2)
  today                  show today's log and totals
  foods                  list all known foods
  rm <#>                 remove entry number # from today
  addfood                add a new food to the database (guided)
  clear                  clear today's log
  help                   show this help
  quit                   exit
"""


def interactive():
    print("Macro tracker — type 'help' for commands, 'quit' to exit.")
    cmd_today(argparse.Namespace())
    while True:
        try:
            raw = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw:
            continue
        parts = raw.split()
        cmd = parts[0].lower()
        rest = parts[1:]
        if cmd in ("quit", "exit", "q"):
            break
        elif cmd == "help":
            print(INTERACTIVE_HELP)
        elif cmd == "today":
            cmd_today(argparse.Namespace())
        elif cmd == "foods":
            cmd_foods(argparse.Namespace())
        elif cmd == "add":
            if len(rest) < 2:
                print("Usage: add <food> <amount>   e.g.  add chicken 200  "
                      "or  add tortilla 2")
                continue
            try:
                amount = float(rest[-1])
            except ValueError:
                print("Amount must be a number, e.g.  add chicken 200")
                continue
            food = " ".join(rest[:-1])
            cmd_add(argparse.Namespace(food=food, grams=amount))
        elif cmd == "rm":
            if not rest or not rest[0].isdigit():
                print("Usage: rm <#>   (see the numbers in 'today')")
                continue
            cmd_rm(argparse.Namespace(index=int(rest[0])))
        elif cmd == "clear":
            if input("Clear today's log? (y/N) ").strip().lower() == "y":
                cmd_clear(argparse.Namespace())
        elif cmd == "addfood":
            _interactive_addfood()
        else:
            print(f"Unknown command '{cmd}'. Type 'help'.")


def _interactive_addfood():
    name = input("Food name: ").strip()
    if not name:
        print("Cancelled.")
        return
    basis = input("Measured per (1) 100 grams or (2) piece/serving? [1/2]: ").strip()
    if basis == "2":
        unit = input("  unit name (e.g. tortilla, egg, cup, scoop): ").strip() or "piece"
        print(f"Enter values PER 1 {unit}:")
    else:
        unit = "100g"
        print("Enter values PER 100g:")
    try:
        protein = float(input("  protein (g): "))
        carbs = float(input("  carbs (g): "))
        fat = float(input("  fat (g): "))
        kcal_in = input("  calories (kcal) [blank = auto from macros]: ").strip()
        kcal = float(kcal_in) if kcal_in else round(protein * 4 + carbs * 4 + fat * 9)
    except ValueError:
        print("Those need to be numbers. Cancelled.")
        return
    cmd_addfood(argparse.Namespace(name=name, protein=protein, carbs=carbs,
                                   fat=fat, kcal=kcal, unit=unit))


# ---------- argparse wiring ----------

def build_parser():
    p = argparse.ArgumentParser(
        description="Local macro & calorie tracker.",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--date", help="operate on a specific date (YYYY-MM-DD)")
    sub = p.add_subparsers(dest="command")

    sp = sub.add_parser("add", help="log a food eaten")
    sp.add_argument("food", help="food name (partial names ok)")
    sp.add_argument("grams", type=float,
                    help="grams (per-100g foods) or count (per-unit foods)")

    sub.add_parser("today", help="show the day's log and totals")
    sub.add_parser("foods", help="list known foods")

    sp = sub.add_parser("rm", help="remove an entry by its number")
    sp.add_argument("index", type=int)

    sub.add_parser("clear", help="clear the day's log")

    sp = sub.add_parser("addfood", help="add a food to the database")
    sp.add_argument("name")
    sp.add_argument("protein", type=float)
    sp.add_argument("carbs", type=float)
    sp.add_argument("fat", type=float)
    sp.add_argument("kcal", type=float)
    sp.add_argument("--unit", default="100g",
                    help="'100g' (default) or a piece name like 'tortilla'")

    return p


def main(argv):
    parser = build_parser()
    args = parser.parse_args(argv)
    date = args.date

    if args.command is None:
        interactive()
        return

    dispatch = {
        "add": lambda: cmd_add(args, date),
        "today": lambda: cmd_today(args, date),
        "foods": lambda: cmd_foods(args),
        "rm": lambda: cmd_rm(args, date),
        "clear": lambda: cmd_clear(args, date),
        "addfood": lambda: cmd_addfood(args),
    }
    dispatch[args.command]()


if __name__ == "__main__":
    main(sys.argv[1:])
