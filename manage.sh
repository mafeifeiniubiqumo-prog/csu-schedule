#!/usr/bin/env bash
# 日常运维（效仿 zonenan-server 的 manage.sh）
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"
COMPOSE="docker compose -f deploy/compose.yml --env-file deploy/.env"

usage() {
  cat <<'EOF'
用法: bash manage.sh <命令>

  start     构建并启动
  stop      停止
  restart   重启
  status    容器状态
  logs      跟随日志（可选服务名，默认 backend）
  update    拉代码 + 重建 + 重启
  health    打一下 /health
EOF
}

case "${1:-}" in
  start)
    [ -f deploy/.env ] || { echo "缺 deploy/.env，先 cp deploy/.env.example deploy/.env"; exit 1; }
    $COMPOSE up -d --build
    ;;
  stop)     $COMPOSE down ;;
  restart)  $COMPOSE restart ;;
  status)   $COMPOSE ps ;;
  logs)     $COMPOSE logs -f --tail=200 "${2:-backend}" ;;
  health)
    port="$(grep -E '^ZONENAN_PORT=' deploy/.env 2>/dev/null | cut -d= -f2)"
    curl -fs "http://127.0.0.1:${port:-8000}/health" && echo
    ;;
  update)
    git pull --ff-only
    $COMPOSE up -d --build
    $COMPOSE ps
    ;;
  *) usage; exit 1 ;;
esac
