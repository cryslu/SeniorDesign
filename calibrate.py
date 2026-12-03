"""Print per-criterion similarity and score for sample answers.

Run from the project root:  python calibrate.py
Use it to check that strong answers score high and weak answers score low,
then adjust "floor" and "ceiling" in rubrics/rubrics.json if needed.
"""
import json
from pathlib import Path
from scoring.evaluate import evaluate

ROOT = Path(__file__).resolve().parent
RUBRICS = json.loads((ROOT / 'rubrics/rubrics.json').read_text())

SAMPLES = {
    'strong': (
        "At my part-time job at the local grocery store, our weekly inventory counts kept coming up short, "
        "and no one knew why. My manager asked me to look into it, and at first I didn't know where to start. "
        "I broke the problem into smaller questions: Which products were missing? When did the issues start to appear? "
        "I compared two months of inventory counts and noticed that most of the shortages were in items delivered on Mondays. "
        "I then checked the delivery receipts and found that damaged items were being thrown away but never logged in our system. "
        "It was a simple fix that involved adding damage logging in our system, and within a month the shortages dropped by about 80 percent. "
        "From this experience, I learned that breaking a vague problem into specific questions makes it much easier to solve."
    ),
    'weak': "I just worked hard and figured it out. It was fine in the end.",
    'off_topic': "My favorite food is pizza and I like to play basketball on weekends.",
}

rubric = RUBRICS['R_BEHAVIOR']
for name, text in SAMPLES.items():
    r = evaluate(text, rubric)
    print(f"\n{name}: {r['score']}/100")
    for c in r['criteria']:
        print(f"  {c['label']:<28} sim={c['similarity']:.3f}  {c['points']}/{c['max_points']}")
    print('  tips:', r['feedback'])