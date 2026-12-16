"""Breaks each pull-pass guard in setup.sh (and the compose file) in turn and checks
that L42 fails on the check that guards it. Works on copies in a new temporary
folder; the repository's files are never touched, and nothing is deleted.
Run: python3 -I tests/breaks/break_setup_sh.py [repo]"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", ".."))
SUITE = os.path.join(ROOT, "tests", "test_setup_sh.py")
SH, DC, RD = "setup.sh", "docker-compose.yml", "README.md"

B = [
    # options (D2, D9, item 7)
    (SH, '''case "$LICENSE_FILE" in
    ""|/*) ;;
    *) LICENSE_FILE="$PWD/$LICENSE_FILE" ;;
esac
''', '', "LO2"),
    (SH, '        --licence|--license)\n', '        --licence)\n', "LO1c"),
    (SH, '        --licence=*|--license=*)\n', '        --licence=*)\n', "LO1d"),
    # 0.1.15's spelling, still taken but no longer shown (ruling 2026-12-15)
    (SH, '        --licence|--license)\n', '        --license)\n', "LO1"),
    (SH, '        --licence=*|--license=*)\n', '        --license=*)\n', "LO1b"),
    (SH, '''        -h|--help)
            usage_line
            exit 0
            ;;
''', '', "LO3"),
    (SH, '''            echo "ERROR: unknown option: $1"
            echo ""
            usage_line
            exit 1
''', '            shift\n', "LO5"),
    # prerequisites (D5, item 1)
    (SH, 'if ! command -v curl &> /dev/null; then', 'if false; then', "LC1"),
    (SH, "if ! DOCKER_SERVER=$(docker version --format '{{.Server.Version}}' 2>&1); then",
         "if ! DOCKER_SERVER=$(echo 29.1.3); then", "LD1"),
    # the images and the license (item 7, D7)
    (SH, 'if images_here; then\n    if [ "$LICENSE_GIVEN" -eq 1 ]; then',
         'if false; then\n    if [ "$LICENSE_GIVEN" -eq 1 ]; then', "LI1"),
    (SH, '''        "${IMAGE_REPO}:relay-${SPARTA_VERSION_DEFAULT}"
''', '', "LI1"),
    (SH, '# ── This release\'s images, and the license that downloads them ──\n',
         'echo "# touched" >> .env\n', "LI3"),
    (SH, '# ── This release\'s images, and the license that downloads them ──\n',
         'echo "# touched" >> .env\n', "LR2"),
    (SH, '    if [ "$(wc -c < "$LICENSE_FILE" | tr -d \' \')" -gt 8192 ]; then',
         '    if [ "$(wc -c < "$LICENSE_FILE" | tr -d \' \')" -gt 9000 ]; then', "LL2"),
    (SH, '    if [ "$(wc -c < "$LICENSE_FILE" | tr -d \' \')" -gt 8192 ]; then',
         '    if [ "$(wc -c < "$LICENSE_FILE" | tr -d \' \')" -ge 8192 ]; then', "LL2b"),
    # the request (as ruled; D4)
    (SH, '    PASS_REPLY=$(curl --silent --show-error --max-time 30 \\\n',
         '    PASS_REPLY=$(curl -L --silent --show-error --max-time 30 \\\n', "LM3"),
    (SH, '        --header "X-Sparta-Version: ${SPARTA_VERSION_DEFAULT}" \\\n',
         '        --header "X-Sparta-Version: 0" \\\n', "LA1"),
    (SH, 'PULL_URL="https://pull.sparta.systems/v1/pass"',
         'PULL_URL="${SPARTA_PULL_URL:-https://pull.sparta.systems/v1/pass}"', "LM2"),
    (SH, 'IMAGE_REPO="592461764167.dkr.ecr.us-east-1.amazonaws.com/sparta"',
         'IMAGE_REPO="${SPARTA_IMAGES:-592461764167.dkr.ecr.us-east-1.amazonaws.com/sparta}"', "LM2"),
    # the answers (ruled 13:19; D6, D8)
    (SH, '    elif [ -n "$PASS_ANSWER" ] && [ "$PASS_CODE" != 200 ]; then',
         '    elif [ "$PASS_CODE" != 200 ]; then', "LW1"),
    (SH, '    if [ "$PASS_CODE" = 200 ] && [ "$PASS_ANSWER" = pass ] && [ -n "$PASS_BODY" ]; then',
         '    if [ "$PASS_CODE" = 200 ] && [ -n "$PASS_BODY" ]; then', "LW3"),
    (SH, '    if [ "$PASS_CODE" = 200 ] && [ "$PASS_ANSWER" = pass ] && [ -n "$PASS_BODY" ]; then',
         '    if [ "$PASS_CODE" = 200 ] && [ "$PASS_ANSWER" = pass ]; then', "LW4"),
    (SH, '        if [ "$PASS_CODE" != 500 ]; then', '        if true; then', "LR6"),
    (SH, "    PASS_BODY=${PASS_BODY%%$'\\n'*}\n", '', "LR7"),
    (SH, '        echo "  This run has changed nothing."\n        exit 1\n    fi\n    if [ ! -f "$LICENSE_FILE" ]',
         '        exit 1\n    fi\n    if [ ! -f "$LICENSE_FILE" ]', "LI3"),
    # the download (D1, D3, item 2)
    (SH, '        DOCKER_HOST="$PASS_ENDPOINT" docker --config "$PASS_DIR/docker" "$@"',
         '        docker --config "$PASS_DIR/docker" "$@"', "LA1"),
    (SH, '    if [ -z "${DOCKER_HOST:-}" ]; then\n        PASS_ENDPOINT=',
         '    if true; then\n        PASS_ENDPOINT=', "LA2"),
    (SH, '''printf '%s' "$PASSWORD" | pass_docker login --username AWS --password-stdin "$REGISTRY" 2>&1''',
         '''pass_docker login --username AWS --password "$PASSWORD" "$REGISTRY" 2>&1''', "LA1"),
    (SH, '        if ! pass_docker pull "$image"; then', '        if ! docker compose --profile relay pull; then', "LA1"),
    (SH, '        if ! pass_docker pull "$image"; then', '        if ! docker compose --profile relay pull; then', "LM3"),
    (SH, '    if ! images_here; then\n        echo ""\n        echo "ERROR: the images were downloaded',
         '    if false; then\n        echo ""\n        echo "ERROR: the images were downloaded', "LQ1"),
    (SH, "    trap 'exit 143' TERM\n", '', "LK1"),
    (SH, '''    trap 'rm -rf "$PASS_DIR"' EXIT\n''', '', "LR1"),
    (SH, '    mkdir -m 700 "$PASS_DIR/docker"', '    mkdir -m 755 "$PASS_DIR/docker"', "LA1"),
    # wording (ruled 14:52)
    (SH, '            echo "    us-east-1, where the registry keeps image layers"\n'
         '            echo "    (prod-us-east-1-starport-layer-bucket.s3.us-east-1.amazonaws.com),"\n'
         '            echo "    on port 443"\n',
         '            echo "    us-east-1 (prod-us-east-1-starport-layer-bucket), where the"\n'
         '            echo "    registry keeps image layers, on port 443"\n', "LP1"),
    # follow-up (ruled 2026-12-07 22:29): one blank line before W7, the full layer host, the Firewall pointer
    (SH, '        # refusals here follow it directly).\n        echo "ERROR: this run must',
         '        # refusals here follow it directly).\n        echo ""\n        echo "ERROR: this run must', "LI3"),
    (RD, '  (`prod-us-east-1-starport-layer-bucket.s3.us-east-1.amazonaws.com`).\n',
         '  (`prod-us-east-1-starport-layer-bucket`).\n', "LM4"),
    (RD, "The server also needs outbound HTTPS to download Sparta's images; the\nthree addresses are under *Requirements*.\n",
         '', "LM5"),
    (SH, '        echo "ERROR: could not log in to Sparta\'s registry with this run\'s download pass."',
         '        echo "ERROR: the registry did not accept this run\'s download pass."', "LG1"),
    # the compose file (item 8)
    (DC, '    image: 592461764167.dkr.ecr.us-east-1.amazonaws.com/sparta:relay-${SPARTA_VERSION:-REPLACE_ME}',
         '    image: spartahq/sparta:relay-${SPARTA_VERSION:-REPLACE_ME}', "LM1"),
]


def main():
    base = tempfile.mkdtemp(prefix="l42-breaks-")
    print(f"copies in {base} (left there; nothing is deleted)")
    bad = 0
    for n, (f, old, new, want) in enumerate(B, 1):
        d = os.path.join(base, f"b{n:02d}")
        os.makedirs(d)
        for x in (SH, DC, RD):
            shutil.copy(os.path.join(ROOT, x), os.path.join(d, x))
        p = os.path.join(d, f)
        s = open(p, encoding="utf-8").read()
        c = s.count(old)
        if c != 1:
            print(f"  ERROR b{n:02d} {want}: the text to break matches {c} times")
            bad += 1
            continue
        open(p, "w", encoding="utf-8").write(s.replace(old, new))
        r = subprocess.run([sys.executable, "-I", SUITE, os.path.join(d, SH)],
                           capture_output=True, text=True, timeout=900)
        fails = re.findall(r"^  FAIL  (\S+)", r.stdout, re.M)
        ok = want in fails and r.returncode != 0
        bad += 0 if ok else 1
        print(f"  {'OK   ' if ok else 'MISS '} b{n:02d} -> {want} FAILS{'' if ok else '  (failed: ' + ' '.join(fails) + ')'}"
              f"   [{len(fails)} failing]")
    print(f"\nbreaks: {len(B) - bad} of {len(B)} caught")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
