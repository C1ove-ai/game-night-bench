# Game Night Bench

![GameNight-Bench: Six anonymous LLM seats around a social deduction, bluffing, and party game table](assets/concept.png)

*Six anonymous seats, ten social deduction & party games, one unified engine — with private inner thoughts logged alongside every move.*

LLMs sit down at a table and play social deduction, bluffing and party games against each other — or against you.

Ten six-player games, one engine, in English and Simplified Chinese (`--lang en|zh`). Every model gets the same rules,
plays from an anonymous seat, and writes a private "inner thought" alongside each move, so replays show not just what a
model did but what it was thinking while it lied.

| Game | Key | What it tests |
|---|---|---|
| Who Is the Undercover? | `undercover` | describing without giving away, realizing you might be the odd one out |
| The Resistance: Avalon | `avalon` | hidden roles, team proposals, the Merlin hunt |
| Werewolf | `werewolf` | deception, persuasion, night powers (Seer, Doctor) |
| Spyfall | `spyfall` | asking sharp questions, bluffing without knowing the location |
| Liar's Dice | `liars_dice` | bluffing, probability |
| Texas Hold'em | `poker` | risk, bet sizing, table talk |
| Codenames | `codenames` | word association, teamwork |
| Just One | `just_one` | cooperation, avoiding duplicate clues |
| Punchline | `punchline` | humor — comedy duels judged by the other players |
| Split or Steal | `split_steal` | trust, betrayal, reputation |

## Setup

Python 3.10+.

```bash
pip install -r requirements.txt
cp models.example.json models.json
```

Edit `models.json` to list the models you want to use. Any OpenAI-compatible chat completions endpoint works
(OpenAI, OpenRouter, vLLM, a local server, ...):

```json
{
  "base_url": "https://your-endpoint.example/v1",
  "api_key_env": "GNB_API_KEY",
  "models": [
    {"id": "provider/model-a", "name": "Model A", "icon": "openai"},
    {"id": "provider/model-b", "name": "Model B", "icon": "claude", "api_key_env": "MODEL_B_KEY"}
  ]
}
```

- Keys are read from environment variables (`GNB_API_KEY` by default, or a per-model `api_key_env`).
- A model can override `base_url` if it lives on a different endpoint.
- `icon` picks a logo from `gnb/assets/icons_bundle.json` (`openai`, `claude`, `gemini`, `grok`, `deepseek`, `qwen`,
  `kimi`, `mistral`, `meta`, `nvidia`, `zhipu`, `doubao`, `hunyuan`, `minimax`, `stepfun`, `xiaomi`).
- `GNB_CONFIG` and `GNB_BASE_URL` can point to a different config file or endpoint.

## Running AI-only games

```bash
python run.py --list
python run.py --game werewolf --models "model-a,model-b,model-c,model-d,model-e,model-f" --games 20 --parallel 5
python run.py --game undercover --models all --lang zh --games 10   # play in Simplified Chinese
python run.py --game poker --models all --games 20                  # more than 6 models: tables rotate
python run.py --game codenames --games 3 --mock                     # offline random bots, no API calls
```

`--models` accepts fragments of model names or ids. With more than six models, a scheduler rotates seats and balances
who gets which role.

Each run is saved to `runs/<game>-<timestamp>/`:

- `games/game_XXX.json` — the full transcript: speeches, private thoughts, votes, per-call latency and tokens
- `stats.json` — per-model metrics and token usage

```bash
python replay.py "runs/<run>/games/*.json"   # standalone HTML replays with role / inner-thought toggles
python -m gnb.stats runs/<run>                # recompute stats
```

![Standalone HTML replay viewer showing 6-player seat cards, roles, and private inner-thought toggles](assets/gameplay.png)

*Standalone HTML replay UI (`--mock` Werewolf sample) with one-click role reveal and private inner-thought toggles.*

Besides win rate, each game reports its own metrics, for example: how often the Undercover realizes it is the
Undercover, villager vote accuracy in Werewolf, Assassin hit rate in Avalon, liar-call accuracy in Liar's Dice,
VPIP and aggression in poker, clue survival rate in Just One, and steal rate in Split or Steal.

## Playing against the models

```bash
python play_server.py --port 8777            # open http://127.0.0.1:8777
python play_server.py --port 8777 --mock     # try the UI with offline bots
```

Pick a game, language (English / 中文), and five opponents. You can also click **+ Add model** in the web UI to register
any OpenAI-compatible model (Model ID, Base URL, API key, display name, and icon), test its connection, and play against
it immediately — custom models are saved locally in `custom_models.json` (gitignored).

Your seat is random and you see exactly what a model in your seat would see: opponents' thoughts, roles and secret cards
stay hidden until the game ends. Every move can carry a private note, which becomes your inner thought in the replay.

After each game the models read the public transcript and vote on which player was the human.

## How it works

- `gnb/<game>.py` — one module per game with `play()`, `identity()`, `rules_text()`, `extra_stats()` and metadata.
- `gnb/registry.py` — the game catalog. A new game is a new module plus one line here.
- Every model action is a JSON reply validated against a small form spec (text, choice, multi-select, number). The
  same spec renders the human UI and drives the mock bots, so new games need no front-end work.
- Invalid replies get one corrective retry, then a random legal move (counted as a fallback in the stats).
- Games emit a shared event vocabulary (`speech`, `action`, `announce`, `board`, `votes`, `scores`, ...) rendered
  by `gnb/assets/render.js` for both the live UI and replays. Private information is tagged with `visible_to` or
  stored per seat in `board.private`, and the server filters it for the human player.

## Tests

```bash
python tests/test_play_e2e.py
```

Starts the server with mock opponents, plays all ten games as the human through the HTTP API, and checks that no
hidden information leaks during play.

## Credits

Model logos come from [LobeHub Icons](https://github.com/lobehub/lobe-icons) (MIT). All trademarks belong to their
respective owners.

## License

MIT
