import json
from pathlib import Path
root=Path(__file__).resolve().parent
p=root/'frontend/public/campus3d'
data=root/'backend/campus/map_data/nsu_v7'
maps=[(data/n).read_text(encoding='utf8') for n in ('floor1.svg','NSU-Floor2-aligned.svg','floor3.svg')]
html=(p/'demo.template').read_text(encoding='utf8').replace('__MAPS__',json.dumps(maps).replace('</','<\\/'))
(p/'index.html').write_text(html,encoding='utf8')
(root/'AccessPath-3D.html').write_text(html,encoding='utf8')
