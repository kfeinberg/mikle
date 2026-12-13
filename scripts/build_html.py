"""Combine src/template.html and data/game-data.json into the single-file game, index.html."""
import json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
src = open(os.path.join(ROOT, 'src', 'template.html')).read()
data = open(os.path.join(ROOT, 'data', 'game-data.json')).read()
json.loads(data)  # validate
assert src.count('__GAME_DATA__') == 1
out = src.replace('__GAME_DATA__', data.replace('</', '<\\/'))
open(os.path.join(ROOT, 'index.html'), 'w').write(out)
print('wrote index.html,', len(out), 'bytes')
