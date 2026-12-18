#!/usr/bin/env bash
set -euo pipefail
cd /srv/qs-technology
test "$(git -C repo branch --show-current)" = feature/deploy_ai_service
test -z "$(git -C repo status --porcelain)"
git -C repo pull --ff-only
rev=$(git -C repo rev-parse --short HEAD)
cfg=repo/deploy/dev
profile=off
if [[ -f crm-profile ]]; then profile=$(cat crm-profile); fi
p149=false
tester=
case "$profile" in
  off) ;;
  p149) p149=true ;;
  p149-c2) p149=true; tester=qs-p15-dev-test ;;
  *) echo "Invalid CRM DEV profile" >&2; exit 1 ;;
esac
flags=("CRM_REVIEW_SEMANTIC_KEY_ENABLED=$p149" "QS_CRM_P149=$p149" "CRM_DEV_C2_TESTER=$tester")
drafts=false
if [[ -f crm-drafts ]]; then
  case "$(cat crm-drafts)" in
    on) drafts=true ;;
    off) ;;
    *) echo "Invalid CRM DEV draft switch" >&2; exit 1 ;;
  esac
fi
flags+=("QS_CRM_DRAFTS=$drafts")
for switch in scope followup style social independent comparison; do
  value=false
  if [[ -f crm-$switch ]]; then
    case "$(cat crm-$switch)" in
      on) value=true ;;
      workspace)
        [[ "$switch" = scope ]] || exit 1
        value=true
        flags+=("QS_CRM_SCOPE_TESTER=workspace-dev-staff")
        ;;
      off) ;;
      *) echo "Invalid CRM DEV $switch switch" >&2; exit 1 ;;
    esac
  fi
  flags+=("QS_CRM_${switch^^}=$value")
done
sudo caddy validate --config "$PWD/$cfg/Caddyfile"
sudo env REV="$rev" "${flags[@]}" docker compose -f "$cfg/compose.yaml" config -q
git -C repo archive HEAD:backend app requirements.txt Dockerfile | sudo docker build --network host --build-arg BUNDLE_CHAT_TOKENIZERS=1 -t "qs-api:$rev" -
git -C repo archive HEAD deploy/dev/Dockerfile.demo backend/scripts/widget_supabase.py backend/scripts/widget_dev.py | sudo docker build --network host --build-arg REV="$rev" -f deploy/dev/Dockerfile.demo -t "qs-demo-api:$rev" -
git -C repo archive HEAD deploy/dev/Dockerfile.widget package.json package-lock.json vite.widget.config.js vite.config.js index.html src widget-backend/src widget-backend/package.json widget-backend/demo.js widget-backend/demo.html | sudo docker build --network host -f deploy/dev/Dockerfile.widget -t "qs-widget:$rev" -
deploy() {
  sudo env REV="$1" "${flags[@]}" QS_DEMO_ROLLBACK="${QS_DEMO_ROLLBACK:-0}" QS_CRM_ROLLBACK="${QS_CRM_ROLLBACK:-0}" docker compose -f "$2" up -d --wait --wait-timeout 100
}
prior=$(cat deployed.rev 2>/dev/null || true)
if ! deploy "$rev" "$cfg/compose.yaml"; then
  if [[ -n "$prior" && "$prior" != "$rev" ]]; then
    deploy "$prior" compose.yaml
  fi
  exit 1
fi
assets=$(mktemp -d)
trap 'rm -rf -- "$assets"' EXIT
sudo docker cp qs-dev-widget-1:/app/dist/qs-chat - | tar --no-same-owner -xf - -C "$assets"
install -d -m 755 public/qs-chat
for name in frame.css frame.js widget.js; do
  test -s "$assets/qs-chat/$name"
  install -m 644 "$assets/qs-chat/$name" "public/qs-chat/$name"
done
sudo docker cp qs-dev-widget-1:/app/dist/workspace - | tar --no-same-owner -xf - -C "$assets"
test -s "$assets/workspace/index.html"
install -d -m 755 public/workspace/assets
install -m 644 "$assets"/workspace/assets/* public/workspace/assets/
install -m 644 "$assets/workspace/index.html" public/workspace/index.html
sudo install -m 644 "$cfg/Caddyfile" /etc/caddy/Caddyfile
sudo systemctl reload caddy
cp "$cfg/compose.yaml" compose.yaml
printf '%s\n' "$rev" > deployed.rev
sudo env REV="$rev" docker compose ps
curl -fsS http://127.0.0.1:8000/health/db
curl -fsS http://127.0.0.1:8787/health
