# Working in this repo

## House rule: anyone can understand this code

Write for a curious person who has never coded. They should be able to open any file, follow what happens and why, and rebuild it by hand.

**Comments**
- Start every file with a short note: what it does, why it exists, and what it connects to.
- Before each function or block, say what it does and why it was done this way.
- Use short sentences and everyday words. Explain a technical term the first time it appears in a file.
- Comment by block. Only comment a single line if it is confusing or surprising.
- If something tripped us up, say what went wrong and how we fixed it.
- If you don't know why something was done, write "Reason unknown". Never invent a reason.
- When code changes, update its comments in the same change.
- Never put passwords, keys or private details in comments. Visitors can read them.

**Simple code**
- Choose the simplest thing that works for what we need today.
- Use clear, full names. Avoid clever one-liners.
- Don't add a library, tool, build step or layer of structure without asking me first. Explain the plain alternative too.
- Don't build for "maybe later".
- If a beginner couldn't rebuild it from the comments, simplify it.

**Where comments don't go**
- Generated files: comment the script that makes them instead.
- Other people's code, such as libraries: leave it alone.
- Files that can't hold comments, such as JSON: explain them in the nearest README.

**Before finishing any task**
- Check every file you touched against this rule.
- Tell me in plain English what changed, why, and one thing I can learn from it.
