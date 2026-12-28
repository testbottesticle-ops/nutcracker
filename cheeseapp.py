from contextlib import closing
from pathlib import Path
import sqlite3

from flask import Flask, redirect, render_template_string, request, url_for

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096

CHEESES = (
    "Brie",
    "Camembert",
    "Cheddar",
    "Feta",
    "Gouda",
    "Mozzarella",
    "Parmesan",
    "Stilton",
)
DATABASE = Path(__file__).resolve().with_name("cheese_votes.sqlite3")

with closing(sqlite3.connect(DATABASE)) as db, db:
    db.execute("""
        CREATE TABLE IF NOT EXISTS votes (
            id INTEGER PRIMARY KEY,
            cheese TEXT NOT NULL,
            voted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
    """)

PAGE = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{{ "Results" if is_results else "Vote" }} | The Cheese Poll</title>
  <style>
    * { box-sizing: border-box; }

    body {
      margin: 0;
      background: #f8f3e7;
      color: #2f2029;
      font: 1rem/1.5 system-ui, sans-serif;
    }

    .wrap { width: min(44rem, calc(100% - 2rem)); margin-inline: auto; }

    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: .75rem;
      padding: 1.25rem 0;
      border-bottom: 1px solid #d9cbb9;
    }

    .brand { font: bold 1.2rem Georgia, serif; }
    nav { display: flex; gap: .25rem; }
    nav a { padding: .35rem .7rem; border-radius: .4rem; text-decoration: none; }
    a { color: #642d50; }
    nav a[aria-current="page"] { background: #eadce7; font-weight: 700; }

    main { padding-block: clamp(1.75rem, 6vw, 3.75rem); }

    .card {
      padding: clamp(1.15rem, 5vw, 2.5rem);
      background: #fffdf7;
      border: 1px solid #e3d5c3;
      border-top: .4rem solid #eeb651;
      border-radius: 1rem;
      box-shadow: 0 .75rem 2rem #3f25300e;
    }

    h1 {
      margin: 0 0 1.15rem;
      font: bold clamp(2rem, 6vw, 3.4rem)/1.07 Georgia, serif;
      letter-spacing: -.035em;
      max-width: 17ch;
    }

    fieldset { margin: 0; padding: 0; border: 0; min-width: 0; }
    legend { padding: 0; margin-bottom: .75rem; color: #5b4c53; }
    .choices { display: grid; grid-template-columns: 1fr 1fr; gap: .55rem; }

    .choice {
      display: flex;
      align-items: center;
      gap: .65rem;
      padding: .7rem .8rem;
      border: 1px solid #e1d4c3;
      border-radius: .55rem;
      cursor: pointer;
    }

    .choice:hover { background: #f9f0df; }
    .choice:has(input:checked) { background: #f1e3ee; border-color: #78385f; }
    input[type="radio"] { margin: 0; accent-color: #642d50; }

    button {
      margin-top: 1.25rem;
      padding: .72rem 1.15rem;
      border: 0;
      border-radius: .55rem;
      background: #642d50;
      color: white;
      font: inherit;
      font-weight: 700;
      cursor: pointer;
    }

    button:hover { background: #4b1f3b; }
    :focus-visible { outline: 3px solid #9a531a; outline-offset: 3px; }
    .notice { color: #315844; }
    .error { color: #942b38; }

    .chart { list-style: none; margin: 1.35rem 0; padding: 0; }
    .chart li + li { margin-top: .9rem; }
    .chart-label { display: flex; justify-content: space-between; gap: .75rem; }
    .count { color: #5b4c53; font-variant-numeric: tabular-nums; }
    .track { margin-top: .25rem; height: .55rem; border-radius: 1rem; background: #f0e7db; }
    .bar { height: 100%; border-radius: inherit; background: #78385f; }

    @media (max-width: 25rem) {
      .choices { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header class="wrap">
    <span class="brand">The Cheese Poll</span>
    <nav aria-label="Main navigation">
      <a href="{{ url_for('vote') }}"
         {% if not is_results %}aria-current="page"{% endif %}>Vote</a>
      <a href="{{ url_for('results') }}"
         {% if is_results %}aria-current="page"{% endif %}>Results</a>
    </nav>
  </header>

  <main class="wrap">
    <section class="card" aria-labelledby="page-title">
      {% if is_results %}
        <h1 id="page-title">Poll results</h1>
        {% if voted %}<p class="notice">Your vote was recorded.</p>{% endif %}
        {% if total %}
          <p>{{ total }} {{ "vote" if total == 1 else "votes" }} cast</p>
          <ul class="chart" aria-label="Votes by cheese">
            {% for cheese, count, percent in rows %}
              <li>
                <div class="chart-label">
                  <strong>{{ cheese }}</strong>
                  <span class="count">
                    {{ count }} {{ "vote" if count == 1 else "votes" }}
                    ({{ percent }}%)
                  </span>
                </div>
                <div class="track" aria-hidden="true">
                  <div class="bar" style="width: {{ percent }}%"></div>
                </div>
              </li>
            {% endfor %}
          </ul>
        {% else %}
          <p>No votes yet.</p>
          <a href="{{ url_for('vote') }}">Cast the first vote</a>
        {% endif %}
      {% else %}
        <h1 id="page-title">What is your favourite type of cheese?</h1>
        {% if error %}<p class="error" role="alert">{{ error }}</p>{% endif %}
        <form method="post" action="{{ url_for('vote') }}">
          <fieldset>
            <legend>Choose one</legend>
            <div class="choices">
              {% for cheese in cheeses %}
                <label class="choice">
                  <input type="radio" name="cheese" value="{{ cheese }}" required>
                  {{ cheese }}
                </label>
              {% endfor %}
            </div>
          </fieldset>
          <button type="submit">Cast my vote</button>
        </form>
      {% endif %}
    </section>
  </main>
</body>
</html>
"""


@app.route("/", methods=["GET", "POST"])
def vote():
    if request.method == "POST":
        cheese = request.form.get("cheese")
        if cheese not in CHEESES:
            return render_template_string(
                PAGE, cheeses=CHEESES, error="Choose a cheese from the list."
            ), 400

        with closing(sqlite3.connect(DATABASE)) as db, db:
            db.execute("INSERT INTO votes (cheese) VALUES (?)", (cheese,))

        return redirect(url_for("results", voted=1), code=303)

    return render_template_string(PAGE, cheeses=CHEESES)


@app.get("/results")
def results():
    with closing(sqlite3.connect(DATABASE)) as db:
        counts = dict(db.execute("""
            SELECT cheese, COUNT(*)
            FROM votes
            GROUP BY cheese
        """))

    for cheese in CHEESES:
        counts.setdefault(cheese, 0)

    total = sum(counts.values())
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    rows = [
        (cheese, count, round(100 * count / total, 1))
        for cheese, count in ranked
    ] if total else []

    return render_template_string(
        PAGE,
        is_results=True,
        voted=request.args.get("voted") == "1",
        total=total,
        rows=rows,
    )