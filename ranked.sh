#!/bin/bash
# Starter ranked med tokenet fra .env. Tokenet skrives aldri ut.
#   ./ranked.sh                  starter ai.py (V5b) med kamplogg (play_logged.py)
#   GB_V5_T=0 ./ranked.sh        starter som v4
#   GB_V5C=1 ./ranked.sh         starter V5c
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:$PATH"
if [ ! -f .env ]; then
  echo "Fant ikke .env i $(pwd)." >&2
  exit 1
fi
# Leser bare linjen med tokenet (filen kjøres ikke som kode).
token="$(grep -E '^GROCERYBOT_API_KEY=' .env | head -1 | cut -d= -f2- | tr -d "\"' \r")"
if [ -z "$token" ]; then
  echo "Tokenet mangler: lim det inn etter GROCERYBOT_API_KEY= i .env og lagre filen." >&2
  exit 1
fi
export GROCERYBOT_API_KEY="$token"
unset token
stray="$(env | grep -o '^GB_[A-Z0-9_]*' | tr '\n' ' ')"
[ -n "$stray" ] && echo "Merk: disse GB_-variablene er satt og påvirker boten: $stray" >&2
# Kamplogg: boten skriver logs/ranked/<tid>_<by>.jsonl.gz (ranklog.py). Klienten gir ikke ratingen videre
# til boten, så det klienten skriver tas opp i logs/ranked/<tid>.cli.txt (script beholder terminalen som før).
stamp="$(date +%Y%m%d-%H%M%S)"
export GB_LOG_STAMP="$stamp"
mkdir -p logs/ranked
cli="logs/ranked/${stamp}.cli.txt"
# Uten egne argumenter spilles ai.py gjennom play_logged.py (samme bot, med logg). GB_LOG=0 slår loggen av.
# Nyeste Python som finnes: Mac-ens python3 er 3.9, som er ca. 1,5 ganger tregere og fikk tiden til å gå ut på tick 0.
PY=""
for p in python3.13 python3.12 python3.11 python3.10 "$HOME/miniforge3/bin/python3.12" python3; do
  if command -v "$p" >/dev/null 2>&1; then PY="$(command -v "$p")"; break; fi
done
if [ $# -eq 0 ]; then
  echo "Bot: $PY ($("$PY" --version 2>&1)) -u play_logged.py" >&2
  set -- -- "$PY" -u play_logged.py
fi
if [ "${GB_CLI_LOG:-1}" = "0" ]; then
  grocerybot ranked "$@"
  status=$?
else
  script -q "$cli" grocerybot ranked "$@"
  status=$?
  # Tokenet skal aldri ligge i en logg (fjernes om klienten skulle ha skrevet det ut), og nedtelling,
  # fremdriftslinjer og gjentatte skjermbilder fjernes: bare linjene som sier noe blir igjen.
  python3 - "$cli" <<'PY'
import os, sys
sys.path.insert(0, os.getcwd())
key, path = os.environ.get("GROCERYBOT_API_KEY", "").encode(), sys.argv[1]
if os.path.exists(path):
    data = open(path, "rb").read()
    if key:
        data = data.replace(key, b"[skjult]")
    try:
        import ranklog
        data = ranklog.clean_cli(data.decode("utf-8", "replace")).encode()
    except Exception as error:
        print(f"Klarte ikke rydde klientloggen: {error!r}", file=sys.stderr)
    open(path, "wb").write(data)
PY
fi
unset GROCERYBOT_API_KEY
echo
python3 analyze_ranked.py --last || echo "Analysen feilet, loggen ligger i logs/ranked/." >&2
exit $status
