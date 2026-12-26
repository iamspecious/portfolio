"""
morning_priority.py: tells you which customers to deal with first today.

What it does: reads a list of customers and looks for five warning signs in each. Then it prints
three lists: URGENT, WATCH and OK. For every sign it says why it matters and what to do.

Why it exists: someone with dozens of customers can't check them all every morning. It shows the
reasons, not one overall score, because a good score can hide a serious problem. The README
explains this more.

What it connects to: accounts.json, the list of customers (all made up). sample_output.txt shows
what it prints. It needs nothing installed.

To run it, go into this folder first:
  python3 morning_priority.py

Known problem: it only finds accounts.json if you run it from this folder.
"""
import json
from datetime import date

# How many days or weeks before we worry. There are two kinds of customer. "Self-serve" ones signed up
# on their own and don't expect to hear from us much. "Sales-assisted" ones came through a person, so
# silence is a worse sign.
THRESHOLDS = {
    "self_serve": {
        "contact_watch":         45,
        "contact_urgent":        60,
        "usage_decline_watch":    2,
        "usage_decline_urgent":   4,
    },
    "sales_assisted": {
        "contact_watch":         21,
        "contact_urgent":        30,
        "usage_decline_watch":    1,
        "usage_decline_urgent":   3,
    },
}

# These are the same for everyone. All in days.
RENEWAL_WATCH  = 60
RENEWAL_URGENT = 30
TICKET_WATCH   = 5
TICKET_URGENT  = 10


def evaluate_account(account):
    """Checks one customer for the five warning signs. Gives back a list of what it found."""
    ctype = account["customer_type"]
    t = THRESHOLDS[ctype]
    type_label = ctype.replace("_", "-")
    signals = []

    # 1. A payment failed. Always urgent, whoever they are.
    if account["billing_status"] == "failed":
        signals.append({
            "level": "URGENT",
            "signal": "Failed payment",
            "reason": "Billing has lapsed. Every day without resolution raises churn risk and makes the conversation harder.",
            "action": "Call or Slack the account contact today. Resolve payment before opening the renewal conversation.",
        })

    # 2. Their contract is about to end.
    days_renewal = account["days_to_renewal"]
    if days_renewal <= RENEWAL_URGENT:
        signals.append({
            "level": "URGENT",
            "signal": f"Renewal in {days_renewal} days",
            "reason": "The renewal window is closing. If this conversation hasn't started, start it today.",
            "action": "Send a renewal summary this week. Confirm satisfaction, address open concerns, and agree next steps.",
        })
    elif days_renewal <= RENEWAL_WATCH:
        signals.append({
            "level": "WATCH",
            "signal": f"Renewal in {days_renewal} days",
            "reason": "Renewal is approaching. Now is the right time to open the conversation, not closer to the date.",
            "action": "Schedule a renewal check-in. Ask how they're tracking against their original goals.",
        })

    # 3. We haven't spoken for a while.
    days_contact = account["days_since_last_contact"]
    if days_contact >= t["contact_urgent"]:
        signals.append({
            "level": "URGENT",
            "signal": f"{days_contact} days since last contact",
            "reason": f"For a {type_label} customer, silence at {days_contact} days is a late-stage warning sign.",
            "action": "Reach out today. Keep it short — check in on their current work, not on the account.",
        })
    elif days_contact >= t["contact_watch"]:
        signals.append({
            "level": "WATCH",
            "signal": f"{days_contact} days since last contact",
            "reason": f"Approaching the silence threshold for {type_label} accounts. Worth a brief check-in before it becomes a flag.",
            "action": "Send a low-pressure message this week. Reference something specific — a recent product update or their setup.",
        })

    # 4. They're using it less each week.
    weeks_declining = account["usage_weeks_declining"]
    if account["usage_trend"] == "declining" and weeks_declining > 0:
        if weeks_declining >= t["usage_decline_urgent"]:
            signals.append({
                "level": "URGENT",
                "signal": f"Usage declining for {weeks_declining} weeks",
                "reason": "Extended usage decline is the most reliable early churn signal in a PLG product.",
                "action": "Reach out to understand what changed. Ask about their workflow, not about the drop in usage.",
            })
        elif weeks_declining >= t["usage_decline_watch"]:
            signals.append({
                "level": "WATCH",
                "signal": f"Usage declining for {weeks_declining} weeks",
                "reason": "Usage has started dipping. Could be seasonal; could be structural. Worth watching.",
                "action": "Flag for review. If it continues another week, reach out proactively.",
            })

    # 5. They asked for help and are still waiting.
    if account["has_open_support_ticket"]:
        ticket_age = account["support_ticket_age_days"]
        if ticket_age >= TICKET_URGENT:
            signals.append({
                "level": "URGENT",
                "signal": f"Support ticket open {ticket_age} days",
                "reason": "A ticket this old is no longer just a technical issue — it's a relationship signal.",
                "action": "Escalate internally today. Message the customer directly to acknowledge the delay.",
            })
        elif ticket_age >= TICKET_WATCH:
            signals.append({
                "level": "WATCH",
                "signal": f"Support ticket open {ticket_age} days",
                "reason": "Ticket is aging. Customers notice when issues go quiet.",
                "action": "Check ticket status. If it's stuck, escalate to support engineering.",
            })

    return signals


def priority_score(account, signals):
    """
    Decides who comes first in the urgent list.

    Each urgent sign is worth 10 and each watch sign 1. If two customers tie, the one who pays more
    goes first. ("arr" is what they pay in a year.)
    """
    urgent_count = sum(1 for s in signals if s["level"] == "URGENT")
    watch_count  = sum(1 for s in signals if s["level"] == "WATCH")
    # A failed payment jumps the queue, because it gets worse every day.
    billing_boost = 5 if account["billing_status"] == "failed" else 0
    return (urgent_count + billing_boost) * 10 + watch_count, account["arr"]


def format_account(account, signals):
    """Turns one customer and their warning signs into lines of text."""
    type_label = account["customer_type"].replace("_", "-")
    header = f"  {account['name']}  ({account['arr_tier']}, {type_label})"
    lines = [header]
    # Urgent signs first.
    for sig in sorted(signals, key=lambda s: 0 if s["level"] == "URGENT" else 1):
        lines.append(f"    [{sig['level']}]  {sig['signal']}")
        lines.append(f"            Why:  {sig['reason']}")
        lines.append(f"         Action:  {sig['action']}")
    return "\n".join(lines)


def main():
    """Reads the customers, sorts them into the three lists, and prints them."""
    with open("accounts.json") as f:
        accounts = json.load(f)

    # Check everyone, then split them into three lists. Anyone with even one urgent sign goes in "urgent".
    evaluated = [(a, evaluate_account(a)) for a in accounts]

    urgent = [(a, s) for a, s in evaluated if any(x["level"] == "URGENT" for x in s)]
    watch  = [(a, s) for a, s in evaluated if not any(x["level"] == "URGENT" for x in s) and s]
    ok     = [(a, s) for a, s in evaluated if not s]

    urgent.sort(key=lambda x: priority_score(x[0], x[1]), reverse=True)
    watch.sort(key=lambda x: (len(x[1]), x[0]["arr"]), reverse=True)

    print(f"MORNING PRIORITY LIST — {date.today().isoformat()}")
    print("=" * 60)

    # Print each list, but only if there's someone in it.
    if urgent:
        print(f"\nURGENT  ({len(urgent)} account{'s' if len(urgent) != 1 else ''})\n")
        for a, s in urgent:
            print(format_account(a, s))
            print()

    if watch:
        print(f"WATCH  ({len(watch)} account{'s' if len(watch) != 1 else ''})\n")
        for a, s in watch:
            print(format_account(a, s))
            print()

    # The customers who are fine. Some have an "expansion signal", a hint that they might want to buy more,
    # so we show that too. (Nothing uses "ok_lines". It's left over.)
    ok_lines = [f"  {a['name']}  ({a['arr_tier']}, {a['customer_type'].replace('_', '-')})" for a, _ in ok]
    expansion = [(a, s) for a, s in evaluated if a.get("expansion_signal")]
    ok_expansion = [a for a, _ in expansion if not any(x["level"] in ("URGENT", "WATCH") for x in evaluate_account(a))]

    if ok or ok_expansion:
        print(f"OK  ({len(ok)} account{'s' if len(ok) != 1 else ''})\n")
        for a, _ in ok:
            line = f"  {a['name']}  ({a['arr_tier']}, {a['customer_type'].replace('_', '-')})"
            if a.get("expansion_signal"):
                line += f"\n    ↑ expansion signal: {a['expansion_signal']}"
            print(line)


if __name__ == "__main__":
    main()
