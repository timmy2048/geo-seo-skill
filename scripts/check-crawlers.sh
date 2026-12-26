#!/usr/bin/env bash
# check-crawlers.sh — Live HTTP audit for search and AI-search crawlers.
#
# Usage:
#   ./scripts/check-crawlers.sh https://example.com
#   ./scripts/check-crawlers.sh https://example.com https://ru.example.com
#
# For each base URL, requests /, /robots.txt, and /sitemap.xml as:
#   ChatGPT-User, OAI-SearchBot, GPTBot, PerplexityBot, ClaudeBot,
#   Googlebot, Bingbot, YandexBot
#
# Prints HTTP status, redirect target, payload size, and any
# cf-mitigated / x-robots-tag headers. Does not follow redirects.
#
# Options:
#   --json    Emit a JSON report instead of the text table
#   --strict  Exit 3 when a soft warning is present (403/429, cf-mitigated,
#             noindex/none/noai/nofollow, other non-2xx/3xx, near-empty home)
#
# Exit codes:
#   0  All requests completed (and, with --strict, no soft warnings)
#   1  Usage error
#   2  One or more requests failed at the transport layer
#   3  --strict was supplied and at least one soft warning was present

set -u

usage() {
  cat <<'EOF'
Usage: check-crawlers.sh [--json] [--strict] <base-url> [base-url...]

Example:
  ./scripts/check-crawlers.sh --strict https://example.com https://ru.example.com

Each base URL is probed at /, /robots.txt, and /sitemap.xml with
eight crawler user-agents. Redirects are reported, not followed.
EOF
}

JSON_OUTPUT=0
STRICT=0
BASES=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --json) JSON_OUTPUT=1 ;;
    --strict) STRICT=1 ;;
    --) shift; BASES+=("$@"); break ;;
    -h|--help) usage; exit 0 ;;
    -*) echo "error: unknown option: $1" >&2; usage >&2; exit 1 ;;
    *) BASES+=("$1") ;;
  esac
  shift
done

if [[ ${#BASES[@]} -lt 1 ]]; then
  usage >&2
  exit 1
fi

if ! command -v curl >/dev/null 2>&1; then
  echo "error: curl is required" >&2
  exit 1
fi

# Official, publicly documented user-agent strings (kept close to vendor docs).
# Format: name<TAB>user-agent
CRAWLERS="$(cat <<'EOF'
ChatGPT-User	Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot
OAI-SearchBot	Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot
GPTBot	Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; GPTBot/1.0; +https://openai.com/gptbot
PerplexityBot	Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)
ClaudeBot	Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)
Googlebot	Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)
Bingbot	Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)
YandexBot	Mozilla/5.0 (compatible; YandexBot/3.0; +http://yandex.com/bots)
EOF
)"

PATHS=("/" "/robots.txt" "/sitemap.xml")

TIMEOUT_SECS="${CHECK_CRAWLERS_TIMEOUT:-20}"
TMPDIR="$(mktemp -d "${TMPDIR:-/tmp}/check-crawlers.XXXXXX")"
cleanup() { rm -rf "$TMPDIR"; }
trap cleanup EXIT

normalize_base() {
  local raw="$1"
  # Trim leading and trailing whitespace, then a single trailing slash.
  raw="${raw#"${raw%%[![:space:]]*}"}"
  raw="${raw%"${raw##*[![:space:]]}"}"
  if [[ ! "$raw" =~ ^https?:// ]]; then
    raw="https://${raw}"
  fi
  raw="${raw%/}"
  printf '%s' "$raw"
}

header_value() {
  local file="$1"
  local name="$2"
  # Case-insensitive lookup; join repeated headers with "; ".
  grep -i "^${name}[[:space:]]*:" "$file" 2>/dev/null \
    | sed 's/\r$//' \
    | sed 's/^[^:]*:[[:space:]]*//' \
    | paste -sd '; ' -
}


json_escape() {
  local value="$1"
  value="${value//\\/\\\\}"
  value="${value//\"/\\\"}"
  value="${value//$'\n'/\\n}"
  value="${value//$'\r'/\\r}"
  value="${value//$'\t'/\\t}"
  printf '%s' "$value"
}

completed=0
transport_failures=0
warn_count=0
JSON_ROWS=()

print_table_header() {
  printf '  %-16s %-16s %-6s %-8s %-44s %s\n' \
    "Path" "Crawler" "Status" "Bytes" "Redirect" "Flags"
  printf '  %-16s %-16s %-6s %-8s %-44s %s\n' \
    "----------------" "----------------" "------" "--------" "--------------------------------------------" "-----"
}

for raw_base in "${BASES[@]}"; do
  base="$(normalize_base "$raw_base")"
  if [[ $JSON_OUTPUT -eq 0 ]]; then
    printf '\n== %s ==\n\n' "$base"
    print_table_header
  fi

  while IFS=$'\t' read -r crawler_name crawler_ua; do
    [[ -z "$crawler_name" ]] && continue
    for path in "${PATHS[@]}"; do
      url="${base}${path}"
      hdr="$TMPDIR/hdr"
      body="$TMPDIR/body"
      : > "$hdr"
      : > "$body"

      status="$(
        curl -sS -D "$hdr" -o "$body" \
          -A "$crawler_ua" \
          --max-time "$TIMEOUT_SECS" \
          --connect-timeout 10 \
          --compressed \
          --http1.1 \
          -w '%{http_code}' \
          "$url" 2>"$TMPDIR/curl.err"
      )"
      curl_ec=$?

      if [[ $curl_ec -ne 0 || -z "$status" || "$status" == "000" ]]; then
        err="$(tr '\n' ' ' < "$TMPDIR/curl.err" | sed 's/[[:space:]]\+/ /g')"
        if [[ $JSON_OUTPUT -eq 0 ]]; then
          printf '  %-16s %-16s %-6s %-8s %-44s %s\n' \
            "$path" "$crawler_name" "ERR" "-" "-" "curl_exit=${curl_ec} ${err}"
        fi
        JSON_ROWS+=("{\"base\":\"$(json_escape "$base")\",\"path\":\"$(json_escape "$path")\",\"crawler\":\"$(json_escape "$crawler_name")\",\"status\":null,\"bytes\":null,\"redirect\":null,\"flags\":\"$(json_escape "curl_exit=${curl_ec} ${err}")\",\"transport_error\":true}")
        transport_failures=$((transport_failures + 1))
        continue
      fi

      bytes="$(wc -c < "$body" | tr -d ' ')"
      location="$(header_value "$hdr" "location")"
      [[ -z "$location" ]] && location="—"
      # Truncate very long redirect targets for table layout.
      if [[ ${#location} -gt 44 ]]; then
        location="${location:0:41}..."
      fi

      flags=()
      cf_mitigated="$(header_value "$hdr" "cf-mitigated")"
      x_robots="$(header_value "$hdr" "x-robots-tag")"
      [[ -n "$cf_mitigated" ]] && flags+=("cf-mitigated=${cf_mitigated}")
      [[ -n "$x_robots" ]] && flags+=("x-robots-tag=${x_robots}")

      flag_str="—"
      if [[ ${#flags[@]} -gt 0 ]]; then
        flag_str="$(IFS='; '; echo "${flags[*]}")"
      fi

      if [[ $JSON_OUTPUT -eq 0 ]]; then
        printf '  %-16s %-16s %-6s %-8s %-44s %s\n' \
          "$path" "$crawler_name" "$status" "$bytes" "$location" "$flag_str"
      fi
      JSON_ROWS+=("{\"base\":\"$(json_escape "$base")\",\"path\":\"$(json_escape "$path")\",\"crawler\":\"$(json_escape "$crawler_name")\",\"status\":${status},\"bytes\":${bytes},\"redirect\":\"$(json_escape "$location")\",\"flags\":\"$(json_escape "$flag_str")\",\"transport_error\":false}")

      completed=$((completed + 1))

      # Soft warnings: challenges, noindex, error statuses, or an empty homepage.
      if [[ -n "$cf_mitigated" ]]; then
        warn_count=$((warn_count + 1))
      fi
      if [[ -n "$x_robots" ]] && grep -Eiq 'noindex|none|noai|nofollow' <<<"$x_robots"; then
        warn_count=$((warn_count + 1))
      fi
      if [[ ! "$status" =~ ^[23] ]]; then
        warn_count=$((warn_count + 1))
      fi
      if [[ "$path" == "/" && "$status" =~ ^2 && "$bytes" -lt 200 ]]; then
        warn_count=$((warn_count + 1))
      fi
    done
  done <<<"$CRAWLERS"
done

if [[ $JSON_OUTPUT -eq 1 ]]; then
  printf '{"schema_version":1,"completed":%s,"transport_failures":%s,"soft_warnings":%s,"strict":%s,"rows":[' \
    "$completed" "$transport_failures" "$warn_count" "$([[ $STRICT -eq 1 ]] && echo true || echo false)"
  for i in "${!JSON_ROWS[@]}"; do
    [[ $i -gt 0 ]] && printf ','
    printf '%s' "${JSON_ROWS[$i]}"
  done
  printf ']}\n'
else
  echo
  echo "Completed: ${completed} request(s). Transport failures: ${transport_failures}. Soft warnings: ${warn_count}."
  echo "Redirects are reported, not followed. A 301/302 to the canonical host or trailing-slash URL is usually fine."
  echo "Treat cf-mitigated, x-robots-tag noindex/none, HTTP 403/429, or a near-empty 200 homepage as a problem to fix."
  echo
fi

if [[ $transport_failures -gt 0 ]]; then
  exit 2
fi
if [[ $STRICT -eq 1 && $warn_count -gt 0 ]]; then
  exit 3
fi
exit 0
