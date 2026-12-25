#!/usr/bin/env python3
"""due.py: "due=yes" when the newest approved pack is two and a half days old, or there is none. The version says when a pack was built."""
import datetime, os, re, subprocess, sys
def due(tags, now):
    built = []
    for t in tags:
        m = re.fullmatch(r'v(20\d\d)\.(\d{1,2})(\d\d)\.(\d{1,4})', t, re.ASCII)
        if m: y, month, day, at = map(int, m.groups()); built.append(datetime.datetime(y, month, day, at // 100, at % 100, tzinfo=datetime.timezone.utc))
    return not built or now - max(built) >= datetime.timedelta(hours=60)
if __name__ == '__main__':
    # approved is what is no pre-release any more
    tags = subprocess.run(['gh', 'api', f"repos/{os.environ['GITHUB_REPOSITORY']}/releases?per_page=100", '--jq', '.[] | select(.prerelease == false and .draft == false) | .tag_name'], check=True, capture_output=True, text=True, timeout=60).stdout.split()
    print('due=' + ('yes' if due(tags, datetime.datetime.now(datetime.timezone.utc)) else 'no'))
