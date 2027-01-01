"""List translations wider than the English they replace (game pixels)."""
import sys
sys.path.insert(0, "tools")
import build_text as b, nftr

t = b.translations()
wide = lambda s: max(b.px(l.strip()) for l in s.split("\n"))
over = sorted(((wide(a) - wide(s), wide(s), wide(a), s) for s, a in t.items()), reverse=True)
bad = [o for o in over if o[0] > 8 and o[2] > 40]
print(len(bad), "wider than English by >8px")
for d, src, ar, s in bad[:45]:
    print(f"+{d} ({src}->{ar}) {s!r}"[:100])
im = [nftr.draw(b.FONT, l.replace("\x01", "").replace("\x02", "")) for k in
      ("Take %d%% more damage", "Missions Left: %d/%d", "Makes it harder for enemies to \x02freeze\x01\nyou.",
       "Once you delete data, it's gone for good!", "Read Roxas's diary and enemy\nprofiles.") if k in t for l in t[k].split("\n")]
from PIL import Image
c = Image.new("RGB", (max(i.width for i in im), sum(i.height for i in im)))
y = 0
for i in im:
    c.paste(i, (c.width - i.width, y)); y += i.height
c.resize((c.width * 4, c.height * 4), Image.NEAREST).save("08_qa/shots/sample_ui.png")
