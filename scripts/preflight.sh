#!/usr/bin/env bash
# TaalMel preflight check for macOS / Linux. Run from the repository root:  bash scripts/preflight.sh
# It only READS your system.
missing=0
check() { # name required command help
  if out=$(eval "$3" 2>/dev/null) && [ -n "$out" ]; then printf "%-24s OK        %s\n" "$1" "$(echo "$out" | head -1)";
  elif [ "$2" = "yes" ]; then printf "%-24s MISSING   %s\n" "$1" "$4"; missing=1;
  else printf "%-24s optional  %s\n" "$1" "$4"; fi
}
check "Git" yes "git --version" "https://git-scm.com/downloads"
check "Node.js" yes "node --version" "Node 22 LTS from https://nodejs.org"
check "npm" yes "npm --version" "comes with Node.js"
check "Python" yes "python3 --version" "Python 3.11 or 3.12"
check "pip" yes "python3 -m pip --version" "python3 -m ensurepip --upgrade"
check "Docker" no "docker --version" "only needed for AWS deploy"
check "Docker engine running" no "docker info --format '{{.ServerVersion}}'" "start Docker Desktop"
check "AWS CLI" no "aws --version" "only needed for AWS work"
check "SAM CLI" no "sam --version" "only needed for AWS deploy"
pyv=$(python3 -c 'import sys;print(f"{sys.version_info[0]}.{sys.version_info[1]}")' 2>/dev/null)
if [ -n "$pyv" ] && [ "$pyv" != "3.11" ] && [ "$pyv" != "3.12" ]; then echo "WARNING: python3 is $pyv. Use 3.11 or 3.12 (e.g. python3.11 -m venv .venv)."; fi
for port in 5173 8787; do
  if (command -v lsof >/dev/null && lsof -iTCP:$port -sTCP:LISTEN >/dev/null 2>&1); then echo "Port $port is in use"; else echo "Port $port is free"; fi
done
df -h . | tail -1 | awk '{print "Free disk space: "$4" (need ~2 GB, 6+ GB with Docker)"}'
[ $missing -eq 0 ] && echo "Required tools are ready." || { echo "Fix the MISSING items, then run again."; exit 1; }
