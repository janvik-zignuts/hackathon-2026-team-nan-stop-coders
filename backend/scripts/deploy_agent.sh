#!/usr/bin/env bash
# Deploys the live interview agent to LiveKit Cloud.
#
#   scripts/deploy_agent.sh [region]      # default region: us-east
#
# It uploads only the files the agent needs, and only the settings listed below. The
# rest of .env, such as the database address, never leaves this computer.
set -euo pipefail
cd "$(dirname "$0")/.."

region="${1:-us-east}"
config="voice_agent/livekit.toml"
settings=(
  OPENAI_MODEL_LIVE TURN_TIMEOUT_MS PROBE_TIMEOUT_MS
  FLUX_STT_MODEL FLUX_EOT_THRESHOLD FLUX_EOT_TIMEOUT_MS FLUX_EAGER_EOT_THRESHOLD
  TTS_VOICE_DEFAULT_HR TTS_VOICE_DEFAULT_TECHNICAL TTS_VOICE_DEFAULT_MANAGER
  INTERRUPTION_MIN_DURATION_S INTERRUPTION_MIN_WORDS REJOIN_TIMEOUT_S NOISE_LIMIT_S
  UNCLEAR_SPEECH_S SCREEN_READING_MODEL SCREEN_READS_MAX
)

# With SKIP_API_KEYS=true, you give these to LiveKit yourself:
#   lk agent update-secrets --secrets-file FILE voice_agent
if [ "${SKIP_API_KEYS:-false}" != "true" ]; then
  settings+=(DEEPGRAM_API_KEY OPEN_AI_API_KEY OPEN_AI_KEY)
fi

command -v lk >/dev/null || { echo "Install the LiveKit CLI: brew install livekit-cli" >&2; exit 1; }
[ -f .env ] || { echo ".env is missing" >&2; exit 1; }

umask 077
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
build="$work/build"
secrets="$work/secrets.env"
mkdir "$build"

for name in "${settings[@]}"; do
  # The last value wins, as in the agent itself. Settings that are not there keep
  # their default
  line="$(grep -E "^${name}=." .env | tail -n 1 || true)"
  if [ -n "$line" ]; then echo "$line" >> "$secrets"; fi
done

{
  echo "LIVEKIT_AGENT_NAME=${DEPLOYED_AGENT_NAME:-verviq-interviewer-cloud}"
  # The files of a container are lost, so the timeline goes to the log
  echo "TIMELINE_TO_LOG=true"
  echo "RECORDER_DIR=/tmp/interview-records"
  if [ -n "${DEPLOYED_BACKEND_URL:-}" ]; then
    echo "PLAN_SOURCE=http"
    echo "RECORDER=http"
    echo "BACKEND_INTERNAL_URL=${DEPLOYED_BACKEND_URL}"
    grep -E "^INTERNAL_SERVICE_TOKEN=." .env | tail -n 1
  else
    echo "No DEPLOYED_BACKEND_URL, so this agent runs only the sample interview" >&2
    echo "PLAN_SOURCE=fixture"
    echo "RECORDER=local"
  fi
} >> "$secrets"

cp requirements.txt requirements-agent.txt voice_agent/Dockerfile "$build/"
rsync -a --exclude '__pycache__' --exclude 'livekit.toml' --exclude 'Dockerfile' \
  voice_agent "$build/"

if [ -f "$config" ]; then
  cp "$config" "$build/livekit.toml"
  lk agent deploy --secrets-file "$secrets" "$build"
else
  result=0
  lk agent create --region "$region" --secrets-file "$secrets" "$build" || result=$?
  # It holds the ID of the agent, not a secret. The next deployment needs it, also when
  # the build failed after the agent was created
  if [ -f "$build/livekit.toml" ]; then cp "$build/livekit.toml" "$config"; fi
  exit "$result"
fi
