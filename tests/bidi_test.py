# Reading order: text from outside (an error message, a title, a file name) put after an Arabic sentence must go in as
# one unit with its own direction (Bidi.Auto) - otherwise, in the Arabic interface, its full stop or closing bracket is
# drawn at the wrong end ("Access denied." -> ".Access denied"). A source check of the places that join them.
# Run: python3 tests/bidi_test.py
import os, re, sys
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "HookNexa.cs"), encoding="utf-8-sig").read()
outside = r"(?:\w+\.Message|err|jobTitle)"
bad = []
for n, line in enumerate(src.splitlines(), 1):
    for m in re.finditer(r'Loc\.T\("[^"]*[؀-ۿ][^"]*", "[^"]*"\) \+ ' + outside + r'\b', line):
        bad.append("%d: %s" % (n, m.group(0)))
for b in bad: print("  " + b)
print(("PASS" if not bad else "FAIL") + " outside text after Arabic goes in through Bidi.Auto (%d places without it)" % len(bad))
sys.exit(1 if bad else 0)
