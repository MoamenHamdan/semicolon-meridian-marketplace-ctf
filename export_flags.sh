#!/usr/bin/env bash
set -euo pipefail

project_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
set -a
source "$project_dir/.env"
set +a

export FLAG_INVOICE_IDOR FLAG_DISCOUNT_LOGIC FLAG_BACKUP_DISCLOSURE FLAG_REWARD_RACE FLAG_CORS
export FLAG_NOSQL FLAG_CACHE FLAG_SSTI FLAG_OAUTH FLAG_DESYNC
python3 - <<'PY' "$project_dir/semicolon-marketplace-flags.json"
import json
import os
import sys

points = {
    'FLAG_INVOICE_IDOR': 100, 'FLAG_DISCOUNT_LOGIC': 100, 'FLAG_BACKUP_DISCLOSURE': 100,
    'FLAG_REWARD_RACE': 200, 'FLAG_CORS': 200, 'FLAG_NOSQL': 200,
    'FLAG_CACHE': 300, 'FLAG_SSTI': 300, 'FLAG_OAUTH': 300, 'FLAG_DESYNC': 500,
}
with open(sys.argv[1], 'w') as file:
    json.dump([{'flag': os.environ[key], 'points': value} for key, value in points.items()], file, indent=2)
print('Wrote ' + sys.argv[1])
PY
