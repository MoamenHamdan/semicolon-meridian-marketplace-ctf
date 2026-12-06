#!/usr/bin/env bash
set -euo pipefail

project_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
env_file="$project_dir/.env"

if [[ ! -f "$env_file" ]]; then
  python3 - <<'PY' "$env_file"
from pathlib import Path
import secrets
import sys

def flag(label):
    return f"semsecCTF{{{label}_{secrets.token_hex(6)}}}"

values = {
    'FLASK_SECRET_KEY': secrets.token_urlsafe(48),
    'STUDENT_USERNAME': 'vera.shopper',
    'STUDENT_PASSWORD': 'Market-Workshop-2026!',
    'FLAG_INVOICE_IDOR': flag('invoice_owner_check'),
    'FLAG_DISCOUNT_LOGIC': flag('client_totals_are_not_prices'),
    'FLAG_BACKUP_DISCLOSURE': flag('backups_belong_off_the_web'),
    'FLAG_REWARD_RACE': flag('one_voucher_twice_is_a_race'),
    'FLAG_CORS': flag('origin_trust_is_not_a_substring'),
    'FLAG_NOSQL': flag('operators_are_not_plain_text'),
    'FLAG_CACHE': flag('unkeyed_headers_poison_cache'),
    'FLAG_SSTI': flag('templates_must_not_evaluate_user_text'),
    'FLAG_OAUTH': flag('oauth_links_need_bound_identity'),
    'FLAG_DESYNC': flag('two_parsers_two_boundaries'),
}
Path(sys.argv[1]).write_text(''.join(f'{name}={value}\n' for name, value in values.items()))
PY
  chmod 600 "$env_file"
  echo "Created .env with fresh CTF configuration."
else
  echo ".env already exists; retaining current values."
fi

set -a
source "$env_file"
set +a

mkdir -p "$project_dir/static/legacy"
cat > "$project_dir/static/legacy/marketplace.config.bak" <<EOF
# Meridian Marketplace legacy deployment backup
APP_MODE=production
EXPORT_BUCKET=marketplace-export-archive
MAIL_TRANSPORT=internal-relay
BACKUP_AUDIT_REFERENCE=${FLAG_BACKUP_DISCLOSURE}
EOF

echo "Created the intended public legacy backup lab asset."
