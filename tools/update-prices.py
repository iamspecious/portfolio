#!/usr/bin/env python3
"""Keeps the Claude prices on this site up to date.

    python3 tools/update-prices.py

What it does: reads Anthropic's own price page and copies the prices we need into
claude-prices.json. If nothing has changed, it leaves the file alone.

Why it exists: the prices used to be typed into each AI tool by hand. Haiku's went
out of date in five of them, and nobody noticed for months. A web page can't read
Anthropic's price page by itself, because browsers only allow that if the other
site agrees, and Anthropic's doesn't. A script like this one isn't a browser, so
it can.

What it connects to: Anthropic's price page, and claude-prices.json. The AI tools
read that file each time they open. .github/workflows/update-prices.yml runs this
script once a day.

If anything looks wrong, it stops and changes nothing. An old price is better than
a made-up one.

To add a model, add a line for it to claude-prices.json, with the name exactly as
it is on the price page.
"""
import json
import os
import re
import sys
import urllib.request

# Adding ".md" to the address gives a plain text version, which is easier to read.
PRICE_PAGE = 'https://platform.claude.com/docs/en/about-claude/pricing.md'

# The main folder of the repo is one level up from this file.
MAIN_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRICE_FILE = os.path.join(MAIN_FOLDER, 'claude-prices.json')


def split_row(line):
    """Cuts one row of a table into its boxes. Rows look like "| one | two |"."""
    return [box.strip() for box in line.strip().strip('|').split('|')]


def find_price_table(page):
    """Finds the main price table. Gives back its headings and its rows.

    The page has several tables, and some list half-price or special deals. We want
    the one with a "Base input tokens" heading. Every line of a table starts with
    "|", so the table ends at the first line that doesn't.
    """
    lines = page.splitlines()
    for number, line in enumerate(lines):
        if line.startswith('|') and 'base input tokens' in line.lower():
            headings = [heading.lower() for heading in split_row(line)]
            rows = []
            for row in lines[number + 1:]:
                if not row.startswith('|'):
                    break
                rows.append(split_row(row))
            return headings, rows
    sys.exit("Stopped: couldn't find the price table. The page may have changed.")


def read_dollars(text, model_name):
    """Turns "$3.75 / MTok" into 3.75. MTok means a million tokens."""
    match = re.match(r'\$(\d+(?:\.\d+)?) / MTok', text)
    if not match or float(match.group(1)) == 0:
        sys.exit(f'Stopped: the price for {model_name} looks wrong: "{text}"')
    price = float(match.group(1))
    # Write 3, not 3.0, so the file stays tidy.
    return int(price) if price == int(price) else price


def write_prices(prices):
    """Saves the file with one model on each line, so a change is easy to spot."""
    lines = [f'  {json.dumps(model_id)}: {{ "name": {json.dumps(price["name"])}, '
             f'"input": {price["input"]}, "output": {price["output"]} }}'
             for model_id, price in prices.items()]
    with open(PRICE_FILE, 'w', encoding='utf-8') as file:
        file.write('{\n' + ',\n'.join(lines) + '\n}\n')


def main():
    """Checks each model in our file against the price page."""
    with open(PRICE_FILE, encoding='utf-8') as file:
        prices = json.load(file)

    # Every program says who it is when it asks for a page. The site turns away Python's
    # usual name, with a "403" error, so we give this script a name of its own. The site's
    # rules for scripts (its robots.txt file) allow this page. Give up after 30 seconds if
    # there's no answer.
    request = urllib.request.Request(PRICE_PAGE, headers={'User-Agent': 'price-check-script/1.0'})
    with urllib.request.urlopen(request, timeout=30) as reply:
        page = reply.read().decode('utf-8')

    headings, rows = find_price_table(page)
    if 'output tokens' not in headings:
        sys.exit("Stopped: the price table has no output column. The page may have changed.")
    input_column = headings.index('base input tokens')
    output_column = headings.index('output tokens')

    changed = False
    for price in prices.values():
        # The name has to match exactly, and only once. Some models have two prices,
        # and we'd have to choose between them.
        matches = [row for row in rows if row[0] == price['name']]
        if len(matches) != 1:
            sys.exit(f"Stopped: found {price['name']} {len(matches)} times on the price page, "
                     'not once.')
        new_input = read_dollars(matches[0][input_column], price['name'])
        new_output = read_dollars(matches[0][output_column], price['name'])

        if (new_input, new_output) != (price['input'], price['output']):
            print(f"{price['name']}: was ${price['input']} in and ${price['output']} out, "
                  f'now ${new_input} in and ${new_output} out')
            price['input'], price['output'] = new_input, new_output
            changed = True

    # Only save once every model has been checked, so the file is never half updated.
    if changed:
        write_prices(prices)
    else:
        print('Prices are up to date.')


if __name__ == '__main__':
    main()
